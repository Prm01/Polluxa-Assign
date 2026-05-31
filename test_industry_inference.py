"""Tests for keyword-based industry inference."""

import unittest

from scraper.utils import infer_industry


class IndustryInferenceTests(unittest.TestCase):
    def test_detects_artificial_intelligence(self):
        text = "Grasp builds generative AI for finance teams."

        self.assertEqual(infer_industry(text), "Artificial Intelligence")

    def test_detects_hr_tech(self):
        text = "FirstWork modernizes HR, hiring, and credentialing for frontline workers."

        self.assertEqual(infer_industry(text), "HR Tech")

    def test_detects_clean_tech(self):
        text = "Iconic Air is a clean tech startup using drone-supported sensors."

        self.assertEqual(infer_industry(text), "CleanTech")

    def test_returns_na_when_no_signal_exists(self):
        text = "The company raised a new funding round from investors."

        self.assertEqual(infer_industry(text), "N/A")


if __name__ == "__main__":
    unittest.main()
