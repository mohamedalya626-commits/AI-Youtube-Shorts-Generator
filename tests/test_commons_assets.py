import unittest

from modules.asset_manager import AssetManager


class CommonsLicenseTests(unittest.TestCase):
    def test_accepts_public_domain_and_permissive_creative_commons(self):
        for license_name in (
            "Public domain",
            "CC0 1.0",
            "CC BY 4.0",
            "CC BY-SA 4.0",
            "Creative Commons Attribution 3.0",
        ):
            with self.subTest(license_name=license_name):
                self.assertTrue(AssetManager._license_is_reusable(license_name))

    def test_rejects_missing_or_restrictive_licenses(self):
        for license_name in (
            "",
            "Unknown",
            "CC BY-NC 4.0",
            "CC BY-NC-SA 4.0",
            "CC BY-ND 4.0",
            "All rights reserved",
        ):
            with self.subTest(license_name=license_name):
                self.assertFalse(AssetManager._license_is_reusable(license_name))


if __name__ == "__main__":
    unittest.main()
