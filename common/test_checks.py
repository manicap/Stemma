import tempfile
from pathlib import Path
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.checks.registry import registry
from django.db import OperationalError
from django.test import TestCase, override_settings

from . import checks
from .checks import check_no_demo_accounts_in_production


class DemoAccountsDeployCheckTests(TestCase):
    """Demo účet nesmí přežít do produkce (``check --deploy``)."""

    def run_check(self, *, debug=False):
        with override_settings(DEBUG=debug):
            return check_no_demo_accounts_in_production(None)

    def test_demo_account_is_an_error_even_when_inactive(self) -> None:
        get_user_model().objects.create_user(
            username="stemma-demo-reader", is_active=False
        )
        self.assertEqual(
            [error.id for error in self.run_check()], ["common.E002"]
        )
        self.assertEqual(self.run_check(debug=True), [])

    def test_family_accounts_pass(self) -> None:
        get_user_model().objects.create_user(username="babicka")
        self.assertEqual(self.run_check(), [])

    def test_missing_database_passes_and_is_not_created(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            database = Path(folder) / "db.sqlite3"
            with (
                patch.object(
                    checks.connection, "is_in_memory_db", return_value=False
                ),
                patch.dict(
                    checks.connection.settings_dict, {"NAME": str(database)}
                ),
            ):
                self.assertEqual(self.run_check(), [])
            self.assertFalse(database.exists())

    def test_unreadable_database_is_an_error(self) -> None:
        with patch.object(
            checks.connection.introspection,
            "table_names",
            side_effect=OperationalError("tajny text"),
        ):
            errors = self.run_check()
        self.assertEqual([error.id for error in errors], ["common.E003"])
        self.assertNotIn("tajny", str(errors[0]))

    def test_check_is_deploy_only(self) -> None:
        self.assertIn(
            check_no_demo_accounts_in_production, registry.deployment_checks
        )
        self.assertNotIn(
            check_no_demo_accounts_in_production, registry.registered_checks
        )
