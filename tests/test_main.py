import unittest

from main import parse_args


class CommandLineTests(unittest.TestCase):
    def test_defaults_to_english_and_private_uploads(self):
        args = parse_args([])

        self.assertEqual(args.lang, "en")
        self.assertEqual(args.voice, "en-US-AvaNeural")
        self.assertEqual(args.privacy, "private")
        self.assertEqual(args.runs, 1)
        self.assertFalse(args.upload)

    def test_portuguese_can_be_selected_explicitly(self):
        args = parse_args(["--lang", "pt-BR"])

        self.assertEqual(args.lang, "pt-BR")

    def test_modern_standard_arabic_can_be_selected(self):
        args = parse_args(["--lang", "ar"])
        self.assertEqual(args.lang, "ar")

    def test_tunisian_arabic_can_be_selected(self):
        args = parse_args(["--lang", "ar-TN"])
        self.assertEqual(args.lang, "ar-TN")

    def test_upload_privacy_is_configurable(self):
        args = parse_args(["--upload", "--privacy", "unlisted"])

        self.assertTrue(args.upload)
        self.assertEqual(args.privacy, "unlisted")

    def test_rejects_zero_runs(self):
        with self.assertRaises(SystemExit):
            parse_args(["--runs", "0"])


if __name__ == "__main__":
    unittest.main()
