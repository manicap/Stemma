import os
from io import StringIO
from secrets import token_urlsafe
from unittest.mock import patch

from django.contrib.auth import authenticate, get_user_model
from django.contrib.auth.models import Group, Permission
from django.core.management import CommandError, call_command
from django.test import TestCase, override_settings

from materials.models import Vault


@override_settings(DEBUG=True)
class BootstrapDemoAccountsCommandTests(TestCase):
    def setUp(self) -> None:
        self.password = f"{token_urlsafe(24)}!Aa7"

    def run_command(self, password: str | None = None) -> str:
        chosen_password = password or self.password
        output = StringIO()
        with patch(
            "accounts.management.commands.bootstrap_demo_accounts.getpass",
            side_effect=(chosen_password, chosen_password),
        ):
            call_command("bootstrap_demo_accounts", stdout=output)
        return output.getvalue()

    def test_command_creates_login_ready_accounts_with_exact_roles(self) -> None:
        output = self.run_command()

        expected = {
            "stemma-demo-reader": "Čtenář",
            "stemma-demo-editor": "Editor",
            "stemma-demo-administrator": "Správce",
        }
        expected_permissions = {
            "stemma-demo-reader": set(),
            "stemma-demo-editor": {
                "events.add_event",
                "events.change_event",
                "people.add_person",
                "people.add_relationship",
                "people.change_person",
                "people.change_relationship",
                "people.add_personname",
                "people.change_personname",
                "places.add_place",
                "places.change_place",
                "places.add_residence",
                "places.change_residence",
                "places.add_gravesite",
                "places.change_gravesite",
                "places.add_persongravesite",
                "places.change_persongravesite",
            },
            "stemma-demo-administrator": {
                "people.add_personname",
                "people.change_personname",
                "places.add_place",
                "places.change_place",
                "places.add_residence",
                "places.change_residence",
                "places.add_gravesite",
                "places.change_gravesite",
                "places.add_persongravesite",
                "places.change_persongravesite",
                "events.add_event",
                "events.change_event",
                "people.add_person",
                "people.add_relationship",
                "people.change_person",
                "people.change_relationship",
                "health.add_healthrecord",
                "health.change_healthrecord",
                "health.delete_healthrecord",
                "accounts.view_restricted_content",
                "accounts.view_admin_only_content",
                "people.view_archived_person",
                "people.view_deleted_person",
            },
        }
        checked_permissions = {
            permission
            for permissions in expected_permissions.values()
            for permission in permissions
        }
        self.assertEqual(get_user_model().objects.count(), 3)
        self.assertEqual(Vault.objects.count(), 3)
        for username, group_name in expected.items():
            with self.subTest(username=username):
                user = get_user_model().objects.get(username=username)
                self.assertEqual(
                    list(user.groups.values_list("name", flat=True)),
                    [group_name],
                )
                self.assertFalse(user.is_staff)
                self.assertFalse(user.is_superuser)
                self.assertTrue(user.is_active)
                self.assertEqual(user.vault.owner_id, user.pk)
                self.assertIsNotNone(
                    authenticate(username=username, password=self.password)
                )
                self.assertEqual(
                    {
                        permission
                        for permission in checked_permissions
                        if user.has_perm(permission)
                    },
                    expected_permissions[username],
                )
                expected_direct_permissions = (
                    {
                        "health.add_healthrecord",
                        "health.change_healthrecord",
                        "health.delete_healthrecord",
                    }
                    if username == "stemma-demo-administrator"
                    else set()
                )
                self.assertEqual(
                    {
                        f"{permission.content_type.app_label}."
                        f"{permission.codename}"
                        for permission in user.user_permissions.select_related(
                            "content_type"
                        )
                    },
                    expected_direct_permissions,
                )
                self.assertIn(username, output)
        self.assertFalse(
            Group.objects.get(name="Správce").permissions.filter(
                content_type__app_label="health",
                codename="delete_healthrecord",
            ).exists()
        )
        self.assertNotIn(self.password, output)

    def test_repeated_run_is_idempotent_and_repairs_demo_identity(self) -> None:
        self.run_command()
        user = get_user_model().objects.get(username="stemma-demo-reader")
        administrator = Group.objects.get(name="Správce")
        editor_permission = Permission.objects.get(
            content_type__app_label="people",
            codename="change_person",
        )
        creator_permission = Permission.objects.get(
            content_type__app_label="people",
            codename="add_person",
        )
        user.groups.set((administrator,))
        user.user_permissions.add(editor_permission)
        Group.objects.get(name="Čtenář").permissions.add(
            editor_permission,
            creator_permission,
        )
        Group.objects.get(name="Editor").permissions.remove(
            editor_permission,
            creator_permission,
        )
        administrator.permissions.remove(editor_permission)
        demo_administrator = get_user_model().objects.get(
            username="stemma-demo-administrator"
        )
        demo_administrator.user_permissions.add(
            Permission.objects.get(
                content_type__app_label="people",
                codename="add_person",
            )
        )
        user.is_staff = True
        user.is_superuser = True
        user.is_active = False
        user.save()

        output = self.run_command()

        self.assertEqual(get_user_model().objects.count(), 3)
        self.assertEqual(Vault.objects.count(), 3)
        user.refresh_from_db()
        self.assertEqual(
            list(user.groups.values_list("name", flat=True)),
            ["Čtenář"],
        )
        self.assertFalse(user.user_permissions.exists())
        self.assertFalse(user.is_staff)
        self.assertFalse(user.is_superuser)
        self.assertTrue(user.is_active)
        self.assertFalse(
            Group.objects.get(name="Čtenář").permissions.filter(
                pk__in=(editor_permission.pk, creator_permission.pk)
            ).exists()
        )
        self.assertEqual(
            Group.objects.get(name="Editor").permissions.filter(
                pk__in=(editor_permission.pk, creator_permission.pk)
            ).count(),
            2,
        )
        self.assertTrue(
            administrator.permissions.filter(pk=editor_permission.pk).exists()
        )
        self.assertTrue(
            administrator.permissions.filter(pk=creator_permission.pk).exists()
        )
        demo_administrator.refresh_from_db()
        self.assertEqual(
            {
                f"{permission.content_type.app_label}.{permission.codename}"
                for permission in (
                    demo_administrator.user_permissions.select_related(
                        "content_type"
                    )
                )
            },
            {
                "health.add_healthrecord",
                "health.change_healthrecord",
                "health.delete_healthrecord",
            },
        )
        self.assertFalse(
            administrator.permissions.filter(
                content_type__app_label="health",
                codename="delete_healthrecord",
            ).exists()
        )
        self.assertIn("nové účty 0, resetované účty 3", output)

    def test_repeated_run_resets_all_passwords(self) -> None:
        self.run_command()
        replacement = f"{token_urlsafe(24)}!Aa7"

        self.run_command(replacement)

        for username in (
            "stemma-demo-reader",
            "stemma-demo-editor",
            "stemma-demo-administrator",
        ):
            with self.subTest(username=username):
                self.assertIsNone(
                    authenticate(username=username, password=self.password)
                )
                self.assertIsNotNone(
                    authenticate(username=username, password=replacement)
                )

    @override_settings(DEBUG=False)
    def test_command_fails_closed_without_prompt_outside_debug(self) -> None:
        with patch(
            "accounts.management.commands.bootstrap_demo_accounts.getpass"
        ) as prompt:
            with self.assertRaisesMessage(
                CommandError,
                "pouze v lokálním režimu DEBUG",
            ):
                call_command("bootstrap_demo_accounts")

        prompt.assert_not_called()
        self.assertFalse(get_user_model().objects.exists())

    def test_password_mismatch_does_not_create_accounts(self) -> None:
        with patch(
            "accounts.management.commands.bootstrap_demo_accounts.getpass",
            side_effect=(self.password, f"{token_urlsafe(24)}!Aa7"),
        ):
            with self.assertRaisesMessage(CommandError, "se neshodují"):
                call_command("bootstrap_demo_accounts")

        self.assertFalse(get_user_model().objects.exists())

    def test_invalid_password_does_not_create_accounts(self) -> None:
        with self.assertRaises(CommandError):
            self.run_command("short")

        self.assertFalse(get_user_model().objects.exists())

    def test_reserved_username_collision_fails_without_changes(self) -> None:
        collision = get_user_model().objects.create_user(
            username="stemma-demo-editor",
            email="owner@example.com",
            password=f"{token_urlsafe(24)}!Aa7",
        )

        with patch(
            "accounts.management.commands.bootstrap_demo_accounts.getpass"
        ) as prompt:
            with self.assertRaisesMessage(
                CommandError,
                "nevytvořil lokální demo bootstrap",
            ):
                call_command("bootstrap_demo_accounts")

        prompt.assert_not_called()
        self.assertEqual(get_user_model().objects.count(), 1)
        collision.refresh_from_db()
        self.assertEqual(collision.email, "owner@example.com")

    def test_missing_role_group_fails_before_prompt_or_write(self) -> None:
        Group.objects.get(name="Editor").delete()

        with patch(
            "accounts.management.commands.bootstrap_demo_accounts.getpass"
        ) as prompt:
            with self.assertRaisesMessage(CommandError, "spusťte migrace"):
                call_command("bootstrap_demo_accounts")

        prompt.assert_not_called()
        self.assertFalse(get_user_model().objects.exists())

    def test_missing_role_permission_fails_before_prompt_or_write(self) -> None:
        Permission.objects.get(
            content_type__app_label="people",
            codename="change_person",
        ).delete()

        with patch(
            "accounts.management.commands.bootstrap_demo_accounts.getpass"
        ) as prompt:
            with self.assertRaisesMessage(CommandError, "spusťte migrace"):
                call_command("bootstrap_demo_accounts")

        prompt.assert_not_called()
        self.assertFalse(get_user_model().objects.exists())

    def test_batch_rolls_back_when_later_account_save_fails(self) -> None:
        user_model = get_user_model()
        original_save = user_model.save
        save_count = 0

        def fail_second_save(instance, *args, **kwargs):
            nonlocal save_count
            save_count += 1
            if save_count == 2:
                raise RuntimeError("Simulované selhání dávky.")
            return original_save(instance, *args, **kwargs)

        with patch.object(user_model, "save", new=fail_second_save):
            with self.assertRaisesMessage(RuntimeError, "selhání dávky"):
                self.run_command()

        self.assertFalse(user_model.objects.exists())


@override_settings(DEBUG=True)
class BootstrapDemoPasswordEnvTests(TestCase):
    """Heslo z proměnné STEMMA_DEMO_PASSWORD bez interakce."""

    def setUp(self) -> None:
        self.password = f"{token_urlsafe(24)}!Aa7"

    def test_env_password_skips_prompts(self) -> None:
        output = StringIO()
        with patch.dict(
            "os.environ", {"STEMMA_DEMO_PASSWORD": self.password}
        ), patch(
            "accounts.management.commands.bootstrap_demo_accounts.getpass"
        ) as prompt:
            call_command("bootstrap_demo_accounts", stdout=output)

        prompt.assert_not_called()
        self.assertNotIn(self.password, output.getvalue())
        self.assertTrue(
            authenticate(username="stemma-demo-editor", password=self.password)
        )

    def test_invalid_env_password_fails_without_echoing_it(self) -> None:
        weak = "short"
        with patch.dict(
            "os.environ", {"STEMMA_DEMO_PASSWORD": weak}
        ), patch(
            "accounts.management.commands.bootstrap_demo_accounts.getpass"
        ) as prompt:
            with self.assertRaises(CommandError) as raised:
                call_command("bootstrap_demo_accounts", stdout=StringIO())

        prompt.assert_not_called()
        self.assertIn("STEMMA_DEMO_PASSWORD", str(raised.exception))
        self.assertNotIn(weak, str(raised.exception))
        self.assertFalse(get_user_model().objects.exists())

    def test_without_env_password_still_prompts_twice(self) -> None:
        with patch.dict("os.environ", {}, clear=False), patch(
            "accounts.management.commands.bootstrap_demo_accounts.getpass",
            side_effect=(self.password, self.password),
        ) as prompt:
            os.environ.pop("STEMMA_DEMO_PASSWORD", None)
            call_command("bootstrap_demo_accounts", stdout=StringIO())

        self.assertEqual(prompt.call_count, 2)
        self.assertTrue(
            authenticate(username="stemma-demo-reader", password=self.password)
        )
