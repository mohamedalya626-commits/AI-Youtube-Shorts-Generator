import unittest

from modules.three_d.video_encoding import build_ffmpeg_command


class BlenderVideoEncodingTests(unittest.TestCase):
    def test_command_pads_odd_dimensions_without_cropping(self):
        command = build_ffmpeg_command(
            "ffmpeg", 12, 1, "/tmp/frames/frame_%04d.png", "/tmp/out.mp4"
        )
        self.assertIn("-vf", command)
        self.assertEqual(
            command[command.index("-vf") + 1],
            "pad=ceil(iw/2)*2:ceil(ih/2)*2",
        )
        self.assertIn("yuv420p", command)
        self.assertNotIn("-s", command)

    def test_command_keeps_frame_rate_and_start_number(self):
        command = build_ffmpeg_command(
            "ffmpeg", 24, 7, "frame_%04d.png", "out.mp4"
        )
        self.assertEqual(command[command.index("-framerate") + 1], "24")
        self.assertEqual(command[command.index("-start_number") + 1], "7")


if __name__ == "__main__":
    unittest.main()
