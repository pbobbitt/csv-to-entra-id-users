import io
import os
import sys
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

import requests

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
import main


class FakeGraph:
    """Stands in for Microsoft Graph and drops the connection on chosen calls."""

    def __init__(self, drop_on=(), starter_accounts=()):
        self.drop_on = set(drop_on)
        self.starter_accounts = starter_accounts
        self.calls = []

    def _call(self, action, who):
        self.calls.append((action, who))
        if (action, who) in self.drop_on:
            raise requests.ConnectionError("connection dropped")

    def get_tenant_identities(self):
        starters = {
            name: {"id": f"id-{name}", "current_upn": f"{name}@contoso.onmicrosoft.com"}
            for name in self.starter_accounts
        }
        return {"exact_upns": set(), "alias_map": {}, "onmicrosoft_users": starters}

    def update_user_upn(self, user_id, new_upn):
        self._call("rename", new_upn)
        return True, None

    def create_user(self, first_name, last_name, email, temp_password):
        self._call("create", email)
        return True, {}

    def delete_user(self, email):
        self._call("delete", email)
        return True


def run_main(graph, names, answers):
    """Runs main.py against the fake and returns everything it printed."""
    people = [
        {"email": f"{n}@example.com", "first_name": n, "last_name": ""} for n in names
    ]
    printed = io.StringIO()
    with (
        patch("main.MSGraphService", return_value=graph),
        patch("main.parse_csv", return_value=people),
        patch("builtins.input", side_effect=["example.com", "users.csv", *answers]),
        redirect_stdout(printed),
    ):
        main.main()
    return printed.getvalue()


class TestUndo(unittest.TestCase):
    def test_drop_while_creating_still_offers_the_undo(self):
        graph = FakeGraph(drop_on=[("create", "chandra@example.com")])
        printed = run_main(graph, ["jace", "chandra", "gideon"], ["y", "n"])

        # Gideon is never tried, and only Jace's confirmed account is removed
        self.assertEqual(
            graph.calls,
            [
                ("create", "jace@example.com"),
                ("create", "chandra@example.com"),
                ("delete", "jace@example.com"),
            ],
        )
        self.assertIn("The connection failed on chandra@example.com", printed)
        self.assertIn("Check that account by hand", printed)

    def test_drop_while_renaming_skips_creating(self):
        graph = FakeGraph(
            drop_on=[("rename", "liliana@example.com")],
            starter_accounts=["jace", "liliana"],
        )
        printed = run_main(graph, ["jace", "liliana", "gideon"], ["y", "n"])

        self.assertEqual(
            graph.calls,
            [
                ("rename", "jace@example.com"),
                ("rename", "liliana@example.com"),
                ("rename", "jace@contoso.onmicrosoft.com"),
            ],
        )
        self.assertIn("The connection failed on liliana@contoso.onmicrosoft.com", printed)

    def test_drop_during_the_undo_does_not_stop_the_rest(self):
        graph = FakeGraph(
            drop_on=[
                ("rename", "jace@contoso.onmicrosoft.com"),
                ("delete", "chandra@example.com"),
            ],
            starter_accounts=["jace", "liliana"],
        )
        names = ["jace", "liliana", "chandra", "gideon"]
        printed = run_main(graph, names, ["y", "y", "n"])

        self.assertEqual(
            graph.calls[-4:],
            [
                ("rename", "jace@contoso.onmicrosoft.com"),
                ("rename", "liliana@contoso.onmicrosoft.com"),
                ("delete", "chandra@example.com"),
                ("delete", "gideon@example.com"),
            ],
        )
        self.assertIn("2 change(s) need fixing by hand", printed)

    def test_drop_on_the_first_person_still_says_to_check(self):
        graph = FakeGraph(drop_on=[("create", "jace@example.com")])
        printed = run_main(graph, ["jace", "gideon"], ["y"])

        self.assertEqual(graph.calls, [("create", "jace@example.com")])
        self.assertIn("The connection failed on jace@example.com", printed)
        self.assertNotIn("No directory modifications were made", printed)


if __name__ == "__main__":
    unittest.main()
