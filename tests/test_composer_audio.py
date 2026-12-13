import unittest
from unittest.mock import call, patch

from modules.composer import Composer


class ComposerAudioTests(unittest.TestCase):
    @patch("modules.composer.ffmpeg.filter")
    def test_final_audio_uses_loudnorm_then_aac_peak_limiter(self, filter_mock):
        filter_mock.side_effect = ["normalized-audio", "limited-audio"]
        result = Composer._normalize_final_audio("input-audio")
        self.assertEqual(result, "limited-audio")
        self.assertEqual(
            filter_mock.call_args_list,
            [
                call("input-audio", "loudnorm", I=-14.0, TP=-1.5, LRA=11),
                call("normalized-audio", "alimiter", limit=0.82,
                     attack=5, release=50, level=0),
            ],
        )

    def test_limiter_level_outside_safe_range_is_rejected(self):
        with patch.dict("os.environ", {"AUDIO_LIMITER_LEVEL": "1.5"}):
            with self.assertRaises(ValueError):
                Composer._normalize_final_audio("input-audio")


if __name__ == "__main__":
    unittest.main()
