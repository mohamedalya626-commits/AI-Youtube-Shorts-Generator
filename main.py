import argparse
import asyncio
import os
import shutil
import sys
import uuid
from datetime import datetime

from dotenv import load_dotenv

from modules.brain import ContentBrain
from modules.asset_manager import AssetManager
from modules.audio import AudioEngine
from modules.composer import Composer

load_dotenv()


def clean_cache(job_id):
    """Remove only this render's private workspace; never touch another job."""
    root = os.path.realpath(os.path.join(os.getcwd(), "assets", "work", "jobs"))
    target = os.path.realpath(os.path.join(root, job_id))
    if os.path.commonpath([root, target]) != root or target == root:
        raise ValueError("Unsafe job workspace path")
    if os.path.isdir(target):
        shutil.rmtree(target)
        print(f"🧹 Removed workspace for job {job_id}.")


def preflight(args=None):
    """
    Verifies everything an unattended run depends on. Returns a list of problems;
    an empty list means the pipeline is safe to start.
    """
    problems = []

    if args is not None and args.upload:
        try:
            import modules.publisher  # noqa: F401
        except ImportError as e:
            problems.append(f"--upload needs the Google client libraries ({e}). "
                            "Run: pip install -r requirements.txt")
        for key in ("YOUTUBE_CLIENT_ID", "YOUTUBE_CLIENT_SECRET", "YOUTUBE_REFRESH_TOKEN"):
            if not os.getenv(key):
                problems.append(f"{key} is not set — run authorize_youtube.py once to mint it.")

    if not shutil.which("ffmpeg"):
        problems.append("ffmpeg not found on PATH — install it (see README Prerequisites).")
    if not shutil.which("ffprobe"):
        problems.append("ffprobe not found on PATH — it ships with ffmpeg.")

    if not os.getenv("GEMINI_API_KEY"):
        print("⚠️ GEMINI_API_KEY is not set — offline script templates will be used when needed.")

    avatar = os.path.join(os.getcwd(), "assets", "avatar", "avatars.mp4")
    if not os.path.exists(avatar):
        # Not fatal: the composer simply skips avatar injection.
        print(f"⚠️ Avatar clip missing at {avatar} — continuing without avatar injection.")

    return problems


def build_output_name(prefix="short"):
    return f"{prefix}_{datetime.now().strftime('%Y%m%d_%H%M%S_%f')}.mp4"


async def generate_one(args):
    """
    Runs the full pipeline once. Returns the final video path, or None on failure.
    """
    lang = getattr(args, 'lang', 'en')
    default_voice = {
        'en': 'en-US-AvaNeural',
        'pt-BR': 'pt-BR-FranciscaNeural',
        'ar': 'ar-SA-HamedNeural',
        'ar-TN': 'ar-TN-HediNeural',
    }.get(lang, 'en-US-AvaNeural')
    voice = args.voice if args.voice != 'en-US-AvaNeural' else default_voice

    # Each render owns a unique workspace; no shared scene/audio cache.
    job_id = uuid.uuid4().hex

    # 1. BRAIN: Get Script
    brain = ContentBrain()
    try:
        topic = args.topic or brain.get_trending_topic()
        if args.topic:
            print(f"🎯 Using provided topic: {topic}")
        script = brain.generate_script(topic, lang=lang)
    except Exception as e:
        print(f"❌ Brain Error: {e}")
        return None

    if not script:
        print("❌ Script generation failed.")
        return None

    # 2. AUDIO: Generate Voice
    audio_engine = AudioEngine(voice=voice, job_id=job_id)
    try:
        script = await audio_engine.process_script(script)
    except Exception as e:
        print(f"❌ Audio Error: {e}")
        return None

    if not script:
        print("❌ No scene produced audio.")
        return None

    # 3. ASSETS: Get Stock Video
    asset_manager = AssetManager(job_id=job_id)
    assets_map = asset_manager.get_videos(script)

    # 4. COMPOSER: Merge Video + Audio
    composer = Composer(job_id=job_id)

    if len(assets_map) != len(script) or any(pair is None for pair in assets_map):
        ready = sum(pair is not None for pair in assets_map)
        print(f"❌ Asset coverage incomplete: {ready}/{len(script)} scenes. Aborting.")
        clean_cache(job_id)
        return None

    final_scene_paths = composer.render_all_scenes(script, assets_map)
    if len(final_scene_paths) != len(script):
        print(f"❌ Render coverage incomplete: {len(final_scene_paths)}/{len(script)} scenes. Aborting.")
        clean_cache(job_id)
        return None

    # 5. STITCH WITH TRANSITIONS
    if not final_scene_paths:
        print("❌ Failed to generate any scenes.")
        return None

    output_name = args.output if (args.output and args.runs == 1) else build_output_name()
    final_path = composer.concatenate_with_transitions(final_scene_paths, output_name)

    # 6. PUBLISH (optional)
    if final_path and args.upload:
        metadata = brain.generate_metadata(topic, script, lang=lang)
        try:
            # Imported here so the render-only path never needs the Google
            # client libraries installed.
            from modules.publisher import YouTubeUploader

            YouTubeUploader().upload(
                final_path,
                title=metadata['title'],
                description=metadata['description'],
                tags=metadata['tags'],
                privacy_status=args.privacy,
            )
        except Exception as e:
            # The video rendered fine; a failed upload should not discard it.
            print(f"❌ Upload Error: {e}")

    if final_path and not args.keep_cache:
        clean_cache(job_id)

    return final_path


async def main_async(args):
    if args.check:
        problems = preflight(args)
        for problem in problems:
            print(f"❌ {problem}")
        if problems:
            return 1
        print("✅ Preflight passed — ready to run.")
        return 0

    problems = preflight(args)
    if problems:
        for problem in problems:
            print(f"❌ {problem}")
        return 1

    produced = []
    for run_index in range(args.runs):
        if args.runs > 1:
            print(f"\n===== RUN {run_index + 1}/{args.runs} =====")
        print("🚀 STARTING AUTOMATION...")

        try:
            final_path = await generate_one(args)
        except Exception as e:
            print(f"❌ Unexpected failure: {e}")
            final_path = None

        if final_path:
            produced.append(final_path)
        elif args.fail_fast:
            print("🛑 Stopping: --fail-fast is set.")
            break

    print(f"\n📦 Produced {len(produced)}/{args.runs} video(s).")
    for path in produced:
        print(f"   • {path}")

    # Non-zero exit tells cron/CI the run needs attention.
    return 0 if len(produced) == args.runs else 1


def parse_args(argv=None):
    parser = argparse.ArgumentParser(
        description="AutoShorts AI — generate faceless YouTube Shorts end-to-end."
    )
    parser.add_argument("--topic", help="Skip the AI topic picker and use this topic.")
    parser.add_argument("--runs", type=int, default=1, help="How many videos to generate (default: 1).")
    parser.add_argument(
        "--lang",
        choices=["en", "pt-BR", "ar", "ar-TN"],
        default="en",
        help="Script and voiceover language: en, pt-BR, ar (Modern Standard Arabic), or ar-TN (Tunisian Arabic).",
    )
    parser.add_argument("--voice", default="en-US-AvaNeural", help="edge-tts voice.")
    parser.add_argument("--output", help="Output filename for a single run (default: timestamped).")
    parser.add_argument("--keep-cache", action="store_true", help="Keep intermediate audio/video files.")
    parser.add_argument("--fail-fast", action="store_true", help="Stop the batch on the first failed run.")
    parser.add_argument("--check", action="store_true", help="Run preflight checks and exit.")
    parser.add_argument("--upload", action="store_true", help="Upload each finished video to YouTube.")
    parser.add_argument("--privacy", choices=("private", "unlisted", "public"), default="private",
                        help="Privacy status for uploads (default: private).")

    args = parser.parse_args(argv)
    if args.runs < 1:
        parser.error("--runs must be at least 1")
    return args


if __name__ == "__main__":
    sys.exit(asyncio.run(main_async(parse_args())))
