"""Regression tests for extracting exact company names from discovery text."""

import unittest

from scraper.company_discovery import _company_name_from_search_text, _record_from_search_result


class CompanyNameExtractionTests(unittest.TestCase):
    def test_extracts_listed_company_from_generic_startup_list(self):
        text = (
            "45 startups with recent $5m-10m raises hiring now. "
            "Here's a list of 45 startups that recently raised $5m-10m and are hiring; "
            "Grasp - generative AI for finance (Stockholm) -; Housr - student housing."
        )

        self.assertEqual(_company_name_from_search_text(text), "Grasp")

    def test_rejects_founder_article_fragment_as_company_name(self):
        result = {
            "title": "Founder Hiring Playbook: $5M Raised, Lessons Learned",
            "snippet": "I'm a founder who raised $5M. Hiring has been harder.",
            "link": "https://www.linkedin.com/posts/example",
        }

        self.assertIsNone(_record_from_search_result(result, "serpapi"))

    def test_strips_search_result_publisher_prefix(self):
        text = "TechCrunch - Acme AI raised $12M to automate billing."

        self.assertEqual(_company_name_from_search_text(text), "Acme AI")


if __name__ == "__main__":
    unittest.main()
