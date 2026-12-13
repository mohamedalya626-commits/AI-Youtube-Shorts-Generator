import os
import asyncio
import edge_tts
import shutil
import subprocess
import wave
import re
from mutagen.mp3 import MP3


class AudioEngine:
    def __init__(self, voice="en-US-AvaNeural", job_id=None):
        self.voice = voice
        self.job_id = job_id or __import__('uuid').uuid4().hex
        self.output_dir = os.path.join(os.getcwd(), "assets", "work", "jobs", self.job_id, "audio")
        os.makedirs(self.output_dir, exist_ok=True)

    @staticmethod
    def _language_code(voice):
        if voice.startswith("ar-"):
            return "ar"
        if voice.startswith("pt-"):
            return "pt"
        return "en"

    @staticmethod
    def _voice_language_matches(voice_info, language):
        values = getattr(voice_info, "languages", []) or []
        decoded = []
        for value in values:
            if isinstance(value, bytes):
                value = value.decode("utf-8", errors="ignore")
            decoded.append(re.sub(r"^[^a-z]+", "", str(value).lower().replace("_", "-")) )
        return any(
            value == language or value.startswith(language + "-") or
            value.endswith("-" + language) or (" " + language) in value
            for value in decoded
        )

    def _generate_piper_audio(self, text, wav_path, language):
        """Use a configured Piper ONNX voice only when its language matches."""
        piper = shutil.which("piper")
        model = os.getenv("PIPER_MODEL", "").strip()
        config = os.getenv("PIPER_CONFIG", "").strip()
        declared_language = os.getenv("PIPER_LANGUAGE", "").strip().lower().replace("_", "-")
        if not piper or not model or not os.path.isfile(model):
            return None

        if declared_language:
            if not (declared_language == language or declared_language.startswith(language + "-")):
                print(f"      ⚠️ Piper voice language '{declared_language}' does not match '{language}'.")
                return None
        else:
            model_name = os.path.basename(model).lower()
            expected_prefixes = {"ar": ("ar_", "arabic"), "en": ("en_", "english"),
                                 "pt": ("pt_", "portuguese")}
            if not any(model_name.startswith(prefix) or prefix in model_name
                       for prefix in expected_prefixes.get(language, ())):
                print("      ⚠️ Set PIPER_LANGUAGE explicitly; refusing an unverified Piper voice.")
                return None

        command = [piper, "--model", model]
        if config and os.path.isfile(config):
            command.extend(["--config", config])
        command.extend(["--output_file", wav_path])
        try:
            subprocess.run(
                command, input=text, text=True, check=True,
                stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, timeout=180,
            )
            if os.path.isfile(wav_path) and os.path.getsize(wav_path) > 1000:
                print(f"      🛟 Local Piper {language} speech generated: {wav_path}")
                return wav_path
        except Exception as error:
            print(f"      ⚠️ Piper {language} voice unavailable: {error}")
        return None

    def _generate_local_audio(self, text, output_path):
        """Use a local voice only when it actually supports the requested language."""
        language = self._language_code(self.voice)
        wav_path = os.path.splitext(output_path)[0] + ".wav"

        piper_audio = self._generate_piper_audio(text, wav_path, language)
        if piper_audio:
            return piper_audio

        espeak = shutil.which("espeak-ng") or shutil.which("espeak")
        if espeak:
            try:
                # Probe the requested voice first. Some runners ship espeak-ng
                # without Arabic voice data; do not silently read Arabic in English.
                probe = subprocess.run(
                    [espeak, "--voices=" + language],
                    check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                    text=True, timeout=15,
                )
                voice_lines = [
                    line for line in probe.stdout.splitlines()
                    if line.strip() and not line.lower().startswith("pty")
                ]
                if voice_lines:
                    subprocess.run(
                        [espeak, "-v", language, "-s", "155", "-w", wav_path, text],
                        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
                        timeout=90,
                    )
                    if os.path.isfile(wav_path) and os.path.getsize(wav_path) > 1000:
                        print(f"      🛟 Local {language} speech generated: {wav_path}")
                        return wav_path
            except Exception as error:
                print(f"      ⚠️ espeak {language} voice unavailable: {error}")

        try:
            import pyttsx3
            engine = pyttsx3.init()
            voices = engine.getProperty("voices") or []
            matching = [voice for voice in voices if self._voice_language_matches(voice, language)]
            if matching:
                engine.setProperty("voice", matching[0].id)
                engine.save_to_file(text, wav_path)
                engine.runAndWait()
                if os.path.isfile(wav_path) and os.path.getsize(wav_path) > 1000:
                    print(f"      🛟 Local system {language} voice generated: {wav_path}")
                    return wav_path
            else:
                print(f"      ⚠️ No installed offline voice supports '{language}'.")
        except Exception as error:
            print(f"      ⚠️ System offline speech unavailable: {error}")
        return None

    async def generate_audio(self, text, output_filename, retries=3):
        """Generate speech online, then use a verified same-language offline voice."""
        output_path = os.path.join(self.output_dir, output_filename)
        last_error = None
        provider = (os.getenv("TTS_PROVIDER") or "auto").strip().lower()
        if provider == "piper":
            wav_path = os.path.splitext(output_path)[0] + ".wav"
            piper_audio = self._generate_piper_audio(
                text, wav_path, self._language_code(self.voice)
            )
            if piper_audio:
                return piper_audio
            raise RuntimeError("TTS_PROVIDER=piper but no matching Piper voice is available.")
        if provider == "local":
            local_audio = self._generate_local_audio(text, output_path)
            if local_audio:
                return local_audio
            raise RuntimeError(
                f"TTS_PROVIDER=local but no offline '{self._language_code(self.voice)}' voice is available."
            )
        if provider not in {"auto", "edge"}:
            raise ValueError("TTS_PROVIDER must be one of: auto, edge, local, piper.")

        for attempt in range(retries):
            try:
                communicate = edge_tts.Communicate(text, self.voice, rate="+10%")
                await communicate.save(output_path)
                if os.path.isfile(output_path) and os.path.getsize(output_path) > 1000:
                    return output_path
                raise RuntimeError("Edge TTS returned an empty or incomplete audio file")
            except Exception as error:
                last_error = error
                print(f"      ⚠️ Audio Error (Attempt {attempt + 1}/{retries}): {error}")
                if os.path.exists(output_path):
                    try:
                        os.remove(output_path)
                    except OSError:
                        pass
                if attempt < retries - 1:
                    await asyncio.sleep(2)

        print("      ⚠️ Edge TTS unavailable; checking same-language local voices.")
        fallback_path = self._generate_local_audio(text, output_path)
        if fallback_path:
            return fallback_path
        raise RuntimeError(
            f"No working online or offline '{self._language_code(self.voice)}' voice is available"
        ) from last_error

    def get_audio_duration(self, file_path):
        try:
            audio = MP3(file_path)
            return audio.info.length
        except Exception:
            try:
                with wave.open(file_path, "rb") as audio:
                    return audio.getnframes() / float(audio.getframerate())
            except Exception as error:
                print(f"❌ Error reading audio length: {error}")
                return 0.0

    async def process_script(self, script_data):
        print(f"🎙️ Starting Audio Generation for {len(script_data)} scenes...")
        narrated = []

        for scene in script_data:
            scene_id = scene["id"]
            text = scene["text"]
            filename = f"voice_{scene_id}.mp3"
            try:
                file_path = await self.generate_audio(text, filename)
                duration = self.get_audio_duration(file_path)
                if duration <= 0:
                    raise RuntimeError("Generated audio has an unreadable duration")
                scene["audio_path"] = file_path
                scene["duration"] = duration
                narrated.append(scene)
                print(f"   ✅ Scene {scene_id}: {duration:.2f}s generated.")
                await asyncio.sleep(1)
            except Exception as error:
                print(f"   ❌ Scene {scene_id} skipped: {error}")
                continue

        if len(narrated) < len(script_data):
            print(f"   ⚠️ {len(script_data) - len(narrated)} scene(s) dropped without usable audio.")
        return narrated
