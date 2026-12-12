import os
import asyncio
import edge_tts
import shutil
import subprocess
import wave
from mutagen.mp3 import MP3

class AudioEngine:
    def __init__(self, voice="en-US-AvaNeural", job_id=None):
        self.voice = voice
        self.job_id = job_id or __import__('uuid').uuid4().hex
        self.output_dir = os.path.join(os.getcwd(), "assets", "work", "jobs", self.job_id, "audio")
        os.makedirs(self.output_dir, exist_ok=True)

    async def generate_audio(self, text, output_filename, retries=3):
        """
        Generates MP3 with retry logic to handle connection drops.
        """
        output_path = os.path.join(self.output_dir, output_filename)
        
        for attempt in range(retries):
            try:
                # Rate +10% for engagement
                communicate = edge_tts.Communicate(text, self.voice, rate="+10%")
                await communicate.save(output_path)
                return output_path
            
            except Exception as e:
                print(f"      ⚠️ Audio Error (Attempt {attempt+1}/{retries}): {e}")
                if attempt < retries - 1:
                    await asyncio.sleep(2) # Wait 2 seconds before retrying
                else:
                    print("      ⚠️ Edge TTS unavailable; checking local speech fallback.")
                    espeak = shutil.which("espeak-ng")
                    if espeak:
                        fallback_path = os.path.splitext(output_path)[0] + ".wav"
                        language = "ar" if self.voice.startswith("ar-") else ("pt" if self.voice.startswith("pt-") else "en")
                        try:
                            subprocess.run(
                                [espeak, "-v", language, "-s", "155", "-w", fallback_path, text],
                                check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
                                timeout=90,
                            )
                            if os.path.isfile(fallback_path) and os.path.getsize(fallback_path) > 1000:
                                print(f"      🛟 Local espeak-ng voice generated: {fallback_path}")
                                return fallback_path
                        except Exception as fallback_error:
                            print(f"      ❌ Local speech fallback failed: {fallback_error}")
                    # Windows can still speak offline through its installed SAPI voices.
                    try:
                        import pyttsx3
                        fallback_path = os.path.splitext(output_path)[0] + ".wav"
                        engine = pyttsx3.init()
                        engine.save_to_file(text, fallback_path)
                        engine.runAndWait()
                        if os.path.isfile(fallback_path) and os.path.getsize(fallback_path) > 1000:
                            print(f"      🛟 System offline voice generated: {fallback_path}")
                            return fallback_path
                    except Exception as system_voice_error:
                        print(f"      ❌ System speech fallback failed: {system_voice_error}")
                    raise e # Re-raise only when all speech fallbacks fail

    def get_audio_duration(self, file_path):
        try:
            audio = MP3(file_path)
            return audio.info.length
        except Exception:
            try:
                with wave.open(file_path, "rb") as audio:
                    return audio.getnframes() / float(audio.getframerate())
            except Exception as e:
                print(f"❌ Error reading audio length: {e}")
                return 0.0

    async def process_script(self, script_data):
        print(f"🎙️ Starting Audio Generation for {len(script_data)} scenes...")

        # Only scenes that actually got audio are kept: the composer reads
        # 'audio_path'/'duration' unconditionally and would crash on a scene
        # that was skipped here.
        narrated = []

        for scene in script_data:
            scene_id = scene['id']
            text = scene['text']
            filename = f"voice_{scene_id}.mp3"
            
            try:
                # Generate Audio
                file_path = await self.generate_audio(text, filename)
                
                # Get Duration
                duration = self.get_audio_duration(file_path)
                if duration <= 0:
                    print(f"   ❌ Skipping Scene {scene_id}: unreadable audio duration.")
                    continue

                # Update Scene Data
                scene['audio_path'] = file_path
                scene['duration'] = duration
                narrated.append(scene)

                print(f"   ✅ Scene {scene_id}: {duration:.2f}s generated.")

                # CRITICAL: Sleep for 1 second to be polite to the API
                # This prevents the "Connection Timeout" error
                await asyncio.sleep(1) 
                
            except Exception as e:
                print(f"   ❌ Skipping Scene {scene_id} due to audio error.")
                continue

        if len(narrated) < len(script_data):
            print(f"   ⚠️ {len(script_data) - len(narrated)} scene(s) dropped without audio.")

        return narrated