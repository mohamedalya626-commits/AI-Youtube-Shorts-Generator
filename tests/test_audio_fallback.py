import sys
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from modules.audio import AudioEngine


class AudioFallbackTests(unittest.TestCase):
    def test_arabic_voice_is_not_confused_with_english_voice(self):
        engine = AudioEngine(voice="ar-SA-ZariyahNeural", job_id="audio-language-test")
        english = SimpleNamespace(languages=[b"\x05en-us"])
        arabic = SimpleNamespace(languages=[b"\x05ar"])
        self.assertFalse(engine._voice_language_matches(english, "ar"))
        self.assertTrue(engine._voice_language_matches(arabic, "ar"))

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
