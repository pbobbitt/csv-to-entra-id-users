import sys
import os
import tempfile
import unittest

# Tell Python to also look in the parent (root) directory for modules
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from csv_handler import parse_csv


class TestCSVHandler(unittest.TestCase):
    def setUp(self):
        # Locate the test file relative to this test script
        self.test_csv_path = os.path.join(os.path.dirname(__file__), "test_users.csv")

    def test_parse_valid_count(self):
        """Positive Test: Should only parse valid users (skipping empty emails)."""
        users = parse_csv(self.test_csv_path)
        # We have 4 rows in the CSV, but 1 has no email, so we expect exactly 3
        self.assertEqual(len(users), 3)

    def test_negative_skips_empty_email_row(self):
        """Negative Test: Rows without an email should be ignored."""
        users = parse_csv(self.test_csv_path)
        names = [u["first_name"] for u in users]
        self.assertNotIn("No", names)

    def test_negative_handles_dirty_whitespace_and_casing(self):
        """Edge Case: Uppercase and untrimmed emails should be cleaned."""
        users = parse_csv(self.test_csv_path)
        messy_user = next((u for u in users if u["first_name"] == "Messy"), None)

        self.assertIsNotNone(messy_user)
        # Should be stripped and lowercased
        self.assertEqual(messy_user["email"], "upper.case@example.com")

    def test_negative_file_not_found(self):
        """Negative Test: Passing a fake path should trigger sys.exit(1)."""
        with self.assertRaises(SystemExit) as cm:
            parse_csv("tests/this_file_does_not_exist.csv")
        self.assertEqual(cm.exception.code, 1)

    def test_wrong_columns_stop_the_script(self):
        """A CSV with other headers should stop, not load zero users quietly."""
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "wrong.csv")
            with open(path, "w", encoding="utf-8") as f:
                f.write("Name,Email\nJace Beleren,jace.beleren@example.com\n")
            with self.assertRaises(SystemExit):
                parse_csv(path)


if __name__ == "__main__":
    unittest.main()
