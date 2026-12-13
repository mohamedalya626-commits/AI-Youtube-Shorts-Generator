import asyncio
import os
import sys
import tempfile
from pathlib import Path
import unittest
from types import SimpleNamespace
from unittest.mock import patch, Mock

from modules.audio import AudioEngine


class AudioFallbackTests(unittest.TestCase):
    def test_local_tts_mode_skips_edge_tts(self):
        engine = AudioEngine(voice="ar-SA-ZariyahNeural", job_id="local-tts-test")
        with patch.dict(os.environ, {"TTS_PROVIDER": "local"}), \
             patch.object(engine, "_generate_local_audio", return_value="/tmp/local.wav") as local, \
             patch("modules.audio.edge_tts.Communicate") as edge:
            result = asyncio.run(engine.generate_audio("مرحبا", "voice.mp3"))
        self.assertEqual(result, "/tmp/local.wav")
        local.assert_called_once()
        edge.assert_not_called()

    def test_piper_mode_skips_edge_tts(self):
        engine = AudioEngine(voice="ar-SA-ZariyahNeural", job_id="piper-only-test")
        with patch.dict(os.environ, {"TTS_PROVIDER": "piper"}), \
             patch.object(engine, "_generate_piper_audio", return_value="/tmp/piper.wav") as piper, \
             patch("modules.audio.edge_tts.Communicate") as edge:
            result = asyncio.run(engine.generate_audio("مرحبا", "voice.mp3"))
        self.assertEqual(result, "/tmp/piper.wav")
        piper.assert_called_once()
        edge.assert_not_called()

    def test_arabic_voice_is_not_confused_with_english_voice(self):
        engine = AudioEngine(voice="ar-SA-ZariyahNeural", job_id="audio-language-test")
        english = SimpleNamespace(languages=[b"\x05en-us"])
        arabic = SimpleNamespace(languages=[b"\x05ar"])
        self.assertFalse(engine._voice_language_matches(english, "ar"))
        self.assertTrue(engine._voice_language_matches(arabic, "ar"))

    def test_piper_generates_offline_arabic_audio_when_language_matches(self):
        engine = AudioEngine(voice="ar-SA-ZariyahNeural", job_id="piper-test")
        with tempfile.TemporaryDirectory() as tmp:
            model = Path(tmp) / "ar_JO-kareem-medium.onnx"
            model.write_bytes(b"mock-model")
            output = Path(tmp) / "voice.wav"
            def fake_run(command, **kwargs):
                output.write_bytes(b"0" * 2048)
                return Mock(returncode=0)
            with patch("modules.audio.shutil.which", return_value="/usr/bin/piper"), \
                 patch("modules.audio.subprocess.run", side_effect=fake_run) as run, \
                 patch.dict(os.environ, {"PIPER_MODEL": str(model), "PIPER_LANGUAGE": "ar_JO"}):
                result = engine._generate_piper_audio("مرحبا", str(output), "ar")
            self.assertEqual(result, str(output))
            self.assertIn("--model", run.call_args.args[0])

    def test_piper_refuses_mismatched_voice_language(self):
        engine = AudioEngine(voice="ar-SA-ZariyahNeural", job_id="piper-mismatch-test")
        with tempfile.TemporaryDirectory() as tmp:
            model = Path(tmp) / "en_US-lessac-medium.onnx"
            model.write_bytes(b"mock-model")
            with patch("modules.audio.shutil.which", return_value="/usr/bin/piper"), \
                 patch("modules.audio.subprocess.run") as run, \
                 patch.dict(os.environ, {"PIPER_MODEL": str(model), "PIPER_LANGUAGE": "en_US"}):
                result = engine._generate_piper_audio("مرحبا", str(Path(tmp)/"voice.wav"), "ar")
            self.assertIsNone(result)
            run.assert_not_called()

    def test_arabic_fallback_does_not_use_default_voice_without_arabic_support(self):
        engine = AudioEngine(voice="ar-SA-ZariyahNeural", job_id="audio-no-arabic-test")
        fake_engine = SimpleNamespace(
            getProperty=lambda name: [SimpleNamespace(languages=[b"\x05en-us"], id="english")],
            runAndWait=lambda: None,
            save_to_file=lambda text, path: None,
            setProperty=lambda name, value: None,
        )
        fake_module = SimpleNamespace(init=lambda: fake_engine)
        with patch("modules.audio.shutil.which", return_value=None), \
             patch.dict(sys.modules, {"pyttsx3": fake_module}):
            self.assertIsNone(engine._generate_local_audio("مرحبا", "/tmp/no-arabic.mp3"))


if __name__ == "__main__":
    unittest.main()
