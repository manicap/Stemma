from unittest.mock import patch

from django.test import SimpleTestCase, override_settings

from . import permissions
from .checks import check_no_temporary_trash_admin_in_production


class TemporaryTrashAdminCheckTests(SimpleTestCase):
    """Dočasný demo správce koše nesmí přežít do produkce (--deploy)."""

    def run_check(self, usernames, *, debug):
        with override_settings(DEBUG=debug), patch.object(
            permissions,
            "_TEMPORARY_TRASH_ADMIN_USERNAMES",
            frozenset(usernames),
        ):
            return check_no_temporary_trash_admin_in_production(None)

    def test_error_when_list_is_not_empty_and_debug_is_off(self) -> None:
        errors = self.run_check({"stemma-demo-administrator"}, debug=False)
        self.assertEqual([error.id for error in errors], ["common.E001"])
        self.assertIn("demo správce", errors[0].msg)

    def test_no_error_when_list_is_empty(self) -> None:
        self.assertEqual(self.run_check(set(), debug=False), [])

    def test_no_error_in_debug(self) -> None:
        self.assertEqual(
            self.run_check({"stemma-demo-administrator"}, debug=True), []
        )

    def test_check_is_deploy_only(self) -> None:
        from django.core.checks.registry import registry

        self.assertIn(
            check_no_temporary_trash_admin_in_production,
            registry.deployment_checks,
        )
        self.assertNotIn(
            check_no_temporary_trash_admin_in_production, registry.registered_checks
        )
