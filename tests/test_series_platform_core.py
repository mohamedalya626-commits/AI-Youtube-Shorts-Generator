import unittest

from modules.series_platform import (
    ApprovalSession,
    CharacterBrief,
    SeriesBible,
    build_character_prompt,
)
from modules.series_platform.core import SeriesValidationError


class SeriesPlatformCoreTests(unittest.TestCase):
    def setUp(self):
        self.series = SeriesBible(
            title="Neon Ascendant",
            genre="modern",
            time_period="Present day",
            location="Tunis",
            world_rules=("Modern technology exists.",),
            power_rules=("Only the protagonist can manipulate gravity.",),
        )
        self.character = CharacterBrief(
            character_id="hero_001",
            name="Sami",
            role="Overpowered protagonist",
            description="A quiet university student hiding immense power.",
            appearance="Modern streetwear, black hair, athletic build.",
            abilities=("Gravity manipulation",),
            scenario_context="A present-day Tunis university is attacked by a supernatural entity.",
        )

    def test_prompt_preserves_selected_modern_genre_and_power_rules(self):
        prompt = build_character_prompt(self.series, self.character)
        self.assertIn("GENRE: modern", prompt)
        self.assertIn("LOCATION: Tunis", prompt)
        self.assertIn("Gravity manipulation", prompt)
        self.assertIn("Only the protagonist can manipulate gravity.", prompt)

    def test_missing_scenario_is_rejected(self):
        bad = CharacterBrief(
            character_id="hero_001", name="Sami", role="Hero",
            description="A hero", appearance="Modern clothes",
        )
        with self.assertRaises(SeriesValidationError):
            build_character_prompt(self.series, bad)

    def test_approval_requires_three_sequential_answers_and_exact_ok(self):
        gate = ApprovalSession(prompt="Approved prompt draft")
        self.assertFalse(gate.can_generate)
        self.assertIn("scenario", gate.question)
        gate.answer("yes")
        self.assertIn("suitable", gate.question)
        gate.answer("yes")
        self.assertIn("exactly: OK", gate.question)
        with self.assertRaises(ValueError):
            gate.answer("yes")
        gate.answer("OK")
        self.assertTrue(gate.can_generate)

    def test_prompt_change_resets_all_approvals(self):
        gate = ApprovalSession(prompt="v1")
        gate.answer("yes")
        gate.answer("yes")
        gate.answer("OK")
        self.assertTrue(gate.can_generate)
        gate.replace_prompt("v2")
        self.assertFalse(gate.can_generate)
        self.assertEqual(gate.stage, 0)

    def test_rejection_stops_generation(self):
        gate = ApprovalSession(prompt="draft")
        gate.answer("no")
        self.assertTrue(gate.cancelled)
        self.assertFalse(gate.can_generate)


if __name__ == "__main__":
    unittest.main()
