"""Standard-library tests of fixture metadata validation."""
import copy
import json
import unittest

from tools.validate_fixtures import (
    DEFAULT_CONTROLS_FILE,
    DEFAULT_FILE,
    validate_cases,
    validate_controls,
)


class FixtureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = json.loads(DEFAULT_FILE.read_text(encoding="utf-8"))
        cls.controls_doc = json.loads(DEFAULT_CONTROLS_FILE.read_text(encoding="utf-8"))

    def test_curated_cases_pass(self):
        self.assertEqual(validate_cases(self.doc), [])

    def test_clean_controls_pass(self):
        self.assertEqual(validate_controls(self.controls_doc), [])
        self.assertGreaterEqual(len(self.controls_doc["controls"]), 5)

    def test_reject_non_empty_expected_findings_on_control(self):
        sample = copy.deepcopy(self.controls_doc)
        sample["controls"][0]["expected_findings"] = [{"summary": "oops"}]
        self.assertTrue(any("expected_findings" in x for x in validate_controls(sample)))

    def test_ten_pinned_cases(self):
        self.assertEqual(len(self.doc["cases"]), 10)
        self.assertEqual(len({c["pr_url"] for c in self.doc["cases"]}), 10)

    def test_reject_duplicate_case(self):
        sample = copy.deepcopy(self.doc)
        sample["cases"].append(copy.deepcopy(sample["cases"][0]))
        self.assertTrue(any("duplicate" in x for x in validate_cases(sample)))

    def test_reject_live_unpinned_sha(self):
        sample = copy.deepcopy(self.doc)
        sample["cases"][0]["head_sha"] = "not-a-commit"
        self.assertTrue(any("head_sha" in x for x in validate_cases(sample)))

    def test_reject_mismatched_url(self):
        sample = copy.deepcopy(self.doc)
        sample["cases"][0]["pr_url"] = "https://example.com/wrong"
        self.assertTrue(any("pr_url" in x for x in validate_cases(sample)))

    def test_reject_non_object_case(self):
        sample = copy.deepcopy(self.doc)
        sample["cases"][0] = None
        self.assertTrue(any("must be an object" in x for x in validate_cases(sample)))


if __name__ == "__main__":
    unittest.main()
