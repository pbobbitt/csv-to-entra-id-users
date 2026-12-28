import os
import sys
import unittest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from matching import sort_users

TENANT = {
    "exact_upns": {"exists@example.com", "rename.me@contoso.onmicrosoft.com"},
    "alias_map": {"alias@example.com": "exists@example.com"},
    "onmicrosoft_users": {
        "rename.me": {"id": "1", "current_upn": "rename.me@contoso.onmicrosoft.com"}
    },
}


class TestSortUsers(unittest.TestCase):
    def group_for(self, email):
        """Returns the names of the groups one person lands in."""
        groups = sort_users([{"email": email}], TENANT)
        return [name for name, people in groups.items() if people]

    def test_existing_account_is_skipped(self):
        self.assertEqual(self.group_for("exists@example.com"), ["exists"])

    def test_alias_is_not_created_again(self):
        self.assertEqual(self.group_for("alias@example.com"), ["alias"])

    def test_starter_address_is_renamed(self):
        self.assertEqual(self.group_for("rename.me@example.com"), ["rename"])

    def test_new_person_is_created(self):
        self.assertEqual(self.group_for("new.person@example.com"), ["create"])


if __name__ == "__main__":
    unittest.main()
