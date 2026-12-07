from importlib import import_module

from django.apps import apps
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.test import TestCase


ELEVATED_PERMISSION_KEYS = {
    ("accounts", "view_restricted_content"),
    ("accounts", "view_admin_only_content"),
    ("people", "view_archived_person"),
    ("people", "view_deleted_person"),
}
PERSON_EDITOR_PERMISSION_KEY = ("people", "change_person")
PERSON_CREATOR_PERMISSION_KEY = ("people", "add_person")
HEALTH_DELETE_PERMISSION_KEY = ("health", "delete_healthrecord")
EVENT_EDITOR_PERMISSION_KEYS = {
    ("events", "add_event"),
    ("events", "change_event"),
}


class InitialPermissionGroupTests(TestCase):
    """Ověření systémových skupin a jejich minimálních oprávnění."""

    migration = import_module(
        "accounts.migrations.0003_initial_permission_groups"
    )

    def group_permission_keys(self, group: Group) -> set[tuple[str, str]]:
        return set(
            group.permissions.values_list(
                "content_type__app_label",
                "codename",
            )
        )

    def test_system_groups_exist(self) -> None:
        self.assertEqual(
            set(
                Group.objects.filter(
                    name__in=("Čtenář", "Editor", "Správce")
                ).values_list("name", flat=True)
            ),
            {"Čtenář", "Editor", "Správce"},
        )

    def test_all_custom_permissions_exist_with_exact_names(self) -> None:
        expected = {
            (
                "accounts",
                "view_restricted_content",
            ): "Může zobrazit omezený obsah",
            (
                "accounts",
                "view_admin_only_content",
            ): "Může zobrazit obsah pouze pro správce",
            (
                "people",
                "view_archived_person",
            ): "Může zobrazit archivované osoby",
            (
                "people",
                "view_deleted_person",
            ): "Může zobrazit měkce odstraněné osoby",
        }
        actual = {
            (permission.content_type.app_label, permission.codename): (
                permission.name
            )
            for permission in Permission.objects.select_related(
                "content_type"
            ).filter(
                content_type__app_label__in=("accounts", "people"),
                codename__in={key[1] for key in expected},
            )
        }

        self.assertEqual(actual, expected)

    def test_reader_and_editor_have_no_elevated_permissions(self) -> None:
        for group_name in ("Čtenář", "Editor"):
            with self.subTest(group=group_name):
                keys = self.group_permission_keys(
                    Group.objects.get(name=group_name)
                )
                self.assertTrue(keys.isdisjoint(ELEVATED_PERMISSION_KEYS))

    def test_person_edit_permission_matches_approved_roles(self) -> None:
        reader_keys = self.group_permission_keys(Group.objects.get(name="Čtenář"))
        editor_keys = self.group_permission_keys(Group.objects.get(name="Editor"))
        administrator_keys = self.group_permission_keys(
            Group.objects.get(name="Správce")
        )

        self.assertNotIn(PERSON_EDITOR_PERMISSION_KEY, reader_keys)
        self.assertIn(PERSON_EDITOR_PERMISSION_KEY, editor_keys)
        self.assertIn(PERSON_EDITOR_PERMISSION_KEY, administrator_keys)

    def test_administrator_has_all_four_elevated_permissions(self) -> None:
        keys = self.group_permission_keys(Group.objects.get(name="Správce"))

        self.assertTrue(ELEVATED_PERMISSION_KEYS.issubset(keys))
        self.assertNotIn(("accounts", "add_user"), keys)
        self.assertNotIn(("people", "delete_person"), keys)

    def test_system_groups_do_not_receive_health_deletion_management(
        self,
    ) -> None:
        for group_name in ("Čtenář", "Editor", "Správce"):
            with self.subTest(group=group_name):
                keys = self.group_permission_keys(
                    Group.objects.get(name=group_name)
                )
                self.assertNotIn(HEALTH_DELETE_PERMISSION_KEY, keys)

    def test_group_membership_does_not_change_user_flags(self) -> None:
        user = get_user_model().objects.create_user(username="administrator")
        user.groups.add(Group.objects.get(name="Správce"))
        user.refresh_from_db()

        self.assertFalse(user.is_staff)
        self.assertFalse(user.is_superuser)

    def test_forward_migration_is_idempotent_and_repairs_assignments(
        self,
    ) -> None:
        permissions = Permission.objects.filter(
            content_type__app_label__in=("accounts", "people"),
            codename__in={key[1] for key in ELEVATED_PERMISSION_KEYS},
        )
        reader = Group.objects.get(name="Čtenář")
        editor = Group.objects.get(name="Editor")
        administrator = Group.objects.get(name="Správce")
        reader.permissions.add(*permissions)
        editor.permissions.add(*permissions)
        administrator.permissions.remove(*permissions)
        Permission.objects.filter(
            content_type__app_label="accounts",
            codename="view_restricted_content",
        ).update(name="Dočasný název")

        self.migration.configure_permission_groups(apps, None)
        self.migration.configure_permission_groups(apps, None)

        self.assertTrue(
            self.group_permission_keys(reader).isdisjoint(
                ELEVATED_PERMISSION_KEYS
            )
        )
        self.assertTrue(
            self.group_permission_keys(editor).isdisjoint(
                ELEVATED_PERMISSION_KEYS
            )
        )
        self.assertTrue(
            ELEVATED_PERMISSION_KEYS.issubset(
                self.group_permission_keys(administrator)
            )
        )
        self.assertEqual(
            Permission.objects.get(
                content_type__app_label="accounts",
                codename="view_restricted_content",
            ).name,
            "Může zobrazit omezený obsah",
        )

    def test_reverse_only_removes_bindings_and_preserves_data(self) -> None:
        user = get_user_model().objects.create_user(username="member")
        administrator = Group.objects.get(name="Správce")
        user.groups.add(administrator)
        permission_ids = set(
            Permission.objects.filter(
                content_type__app_label__in=("accounts", "people"),
                codename__in={key[1] for key in ELEVATED_PERMISSION_KEYS},
            ).values_list("pk", flat=True)
        )

        self.migration.unconfigure_permission_groups(apps, None)

        self.assertEqual(
            Group.objects.filter(
                name__in=("Čtenář", "Editor", "Správce")
            ).count(),
            3,
        )
        self.assertEqual(
            Permission.objects.filter(pk__in=permission_ids).count(),
            4,
        )
        self.assertTrue(
            get_user_model().objects.get(pk=user.pk).groups.filter(
                name="Správce"
            ).exists()
        )
        for group in Group.objects.filter(
            name__in=("Čtenář", "Editor", "Správce")
        ):
            self.assertTrue(
                self.group_permission_keys(group).isdisjoint(
                    ELEVATED_PERMISSION_KEYS
                )
            )


class PersonEditorPermissionMigrationTests(TestCase):
    migration = import_module(
        "accounts.migrations.0004_person_editor_permissions"
    )

    def permission(self) -> Permission:
        return Permission.objects.get(
            content_type__app_label="people",
            codename="change_person",
        )

    def test_forward_is_idempotent_and_repairs_approved_roles(self) -> None:
        permission = self.permission()
        reader = Group.objects.get(name="Čtenář")
        editor = Group.objects.get(name="Editor")
        administrator = Group.objects.get(name="Správce")
        reader.permissions.add(permission)
        editor.permissions.remove(permission)
        administrator.permissions.remove(permission)

        self.migration.grant_person_editor_permission(apps, None)
        self.migration.grant_person_editor_permission(apps, None)

        self.assertFalse(reader.permissions.filter(pk=permission.pk).exists())
        self.assertTrue(editor.permissions.filter(pk=permission.pk).exists())
        self.assertTrue(
            administrator.permissions.filter(pk=permission.pk).exists()
        )

    def test_reverse_removes_only_role_bindings_and_preserves_permission(
        self,
    ) -> None:
        permission = self.permission()
        editor = Group.objects.get(name="Editor")
        user = get_user_model().objects.create_user(username="editor-member")
        user.groups.add(editor)

        self.migration.revoke_person_editor_permission(apps, None)

        self.assertTrue(Permission.objects.filter(pk=permission.pk).exists())
        self.assertTrue(Group.objects.filter(pk=editor.pk).exists())
        self.assertTrue(
            get_user_model().objects.get(pk=user.pk).groups.filter(
                pk=editor.pk
            ).exists()
        )
        self.assertFalse(
            Group.objects.filter(
                name__in=("Editor", "Správce"),
                permissions=permission,
            ).exists()
        )


class PersonCreatorPermissionMigrationTests(TestCase):
    migration = import_module(
        "accounts.migrations.0006_editor_add_person_permission"
    )

    def permission(self) -> Permission:
        return Permission.objects.get(
            content_type__app_label="people",
            codename="add_person",
        )

    def test_forward_grants_only_editor_and_is_idempotent(self) -> None:
        permission = self.permission()
        reader = Group.objects.get(name="Čtenář")
        editor = Group.objects.get(name="Editor")
        administrator = Group.objects.get(name="Správce")
        editor.permissions.remove(permission)
        administrator.permissions.remove(permission)

        self.migration.grant_editor_add_person_permission(apps, None)
        self.migration.grant_editor_add_person_permission(apps, None)

        self.assertFalse(reader.permissions.filter(pk=permission.pk).exists())
        self.assertTrue(editor.permissions.filter(pk=permission.pk).exists())
        self.assertFalse(
            administrator.permissions.filter(pk=permission.pk).exists()
        )

    def test_reverse_removes_only_editor_binding(self) -> None:
        permission = self.permission()
        editor = Group.objects.get(name="Editor")
        reader = Group.objects.get(name="Čtenář")
        reader.permissions.add(permission)

        self.migration.revoke_editor_add_person_permission(apps, None)

        self.assertFalse(editor.permissions.filter(pk=permission.pk).exists())
        self.assertTrue(reader.permissions.filter(pk=permission.pk).exists())
        self.assertTrue(Permission.objects.filter(pk=permission.pk).exists())


class EventEditorPermissionMigrationTests(TestCase):
    migration = import_module(
        "accounts.migrations.0007_editor_event_permissions"
    )

    def permissions(self):
        return Permission.objects.filter(
            content_type__app_label="events",
            codename__in={"add_event", "change_event"},
        )

    def test_forward_and_reverse_touch_only_editor_bindings(self) -> None:
        permissions = tuple(self.permissions())
        permission_ids = tuple(item.pk for item in permissions)
        reader = Group.objects.get(name="Čtenář")
        editor = Group.objects.get(name="Editor")
        administrator = Group.objects.get(name="Správce")
        reader.permissions.add(*permissions)
        editor.permissions.remove(*permissions)
        administrator.permissions.remove(*permissions)

        self.migration.grant_editor_event_permissions(apps, None)
        self.migration.grant_editor_event_permissions(apps, None)

        self.assertEqual(
            set(
                editor.permissions.filter(pk__in=permission_ids).values_list(
                    "content_type__app_label",
                    "codename",
                )
            ),
            EVENT_EDITOR_PERMISSION_KEYS,
        )
        self.assertFalse(
            administrator.permissions.filter(
                pk__in=permission_ids
            ).exists()
        )

        self.migration.revoke_editor_event_permissions(apps, None)

        self.assertFalse(
            editor.permissions.filter(
                pk__in=permission_ids
            ).exists()
        )
        self.assertEqual(
            reader.permissions.filter(pk__in=permission_ids).count(),
            2,
        )


class RelationshipEditorPermissionMigrationTests(TestCase):
    migration = import_module(
        "accounts.migrations.0008_editor_relationship_permissions"
    )

    def permissions(self):
        return Permission.objects.filter(
            content_type__app_label="people",
            content_type__model="relationship",
            codename__in={"add_relationship", "change_relationship"},
        )

    def test_forward_and_reverse_touch_only_editor_bindings(self) -> None:
        permissions = tuple(self.permissions())
        self.assertEqual(len(permissions), 2)
        permission_ids = tuple(item.pk for item in permissions)
        reader = Group.objects.get(name="Čtenář")
        editor = Group.objects.get(name="Editor")
        administrator = Group.objects.get(name="Správce")
        self.assertEqual(
            editor.permissions.filter(pk__in=permission_ids).count(),
            2,
        )
        self.assertFalse(
            reader.permissions.filter(pk__in=permission_ids).exists()
        )
        reader.permissions.add(*permissions)
        editor.permissions.remove(*permissions)
        administrator.permissions.remove(*permissions)

        self.migration.grant_editor_relationship_permissions(apps, None)
        self.migration.grant_editor_relationship_permissions(apps, None)

        self.assertEqual(
            editor.permissions.filter(pk__in=permission_ids).count(),
            2,
        )
        self.assertFalse(
            administrator.permissions.filter(pk__in=permission_ids).exists()
        )

        self.migration.revoke_editor_relationship_permissions(apps, None)

        self.assertFalse(
            editor.permissions.filter(pk__in=permission_ids).exists()
        )
        self.assertEqual(
            reader.permissions.filter(pk__in=permission_ids).count(),
            2,
        )
        self.assertTrue(
            Permission.objects.filter(pk__in=permission_ids).count() == 2
        )


class AdministratorEditorPermissionMigrationTests(TestCase):
    migration = import_module(
        "accounts.migrations.0009_administrator_editor_permissions"
    )
    keys = {
        ("people", "add_person"),
        ("events", "add_event"),
        ("events", "change_event"),
        ("people", "add_relationship"),
        ("people", "change_relationship"),
    }

    def permissions(self):
        return [
            Permission.objects.get(
                content_type__app_label=app_label, codename=codename
            )
            for app_label, codename in self.keys
        ]

    def keys_of(self, group: Group) -> set[tuple[str, str]]:
        return set(
            group.permissions.values_list(
                "content_type__app_label", "codename"
            )
        )

    def test_administrator_has_editor_write_permissions_after_migration(
        self,
    ) -> None:
        administrator = Group.objects.get(name="Správce")
        self.assertTrue(self.keys <= self.keys_of(administrator))

    def test_forward_is_idempotent_and_reverse_touches_only_administrator(
        self,
    ) -> None:
        permissions = self.permissions()
        reader = Group.objects.get(name="Čtenář")
        editor = Group.objects.get(name="Editor")
        administrator = Group.objects.get(name="Správce")
        administrator.permissions.remove(*permissions)
        editor_before = self.keys_of(editor)
        reader_before = self.keys_of(reader)

        self.migration.grant_administrator_editor_permissions(apps, None)
        self.migration.grant_administrator_editor_permissions(apps, None)

        self.assertTrue(self.keys <= self.keys_of(administrator))
        self.assertEqual(self.keys_of(editor), editor_before)
        self.assertEqual(self.keys_of(reader), reader_before)
        self.assertTrue(self.keys_of(reader).isdisjoint(self.keys))

        self.migration.revoke_administrator_editor_permissions(apps, None)

        administrator_keys = self.keys_of(administrator)
        self.assertTrue(administrator_keys.isdisjoint(self.keys))
        self.assertIn(PERSON_EDITOR_PERMISSION_KEY, administrator_keys)
        self.assertTrue(ELEVATED_PERMISSION_KEYS <= administrator_keys)
        self.assertEqual(self.keys_of(editor), editor_before)
        self.assertEqual(self.keys_of(reader), reader_before)
        self.assertEqual(
            Permission.objects.filter(
                pk__in=[item.pk for item in permissions]
            ).count(),
            len(self.keys),
        )


class EditorPersonNamePermissionMigrationTests(TestCase):
    migration = import_module(
        "accounts.migrations.0010_editor_person_name_permissions"
    )
    keys = {("people", "add_personname"), ("people", "change_personname")}

    def keys_of(self, group: Group) -> set[tuple[str, str]]:
        return set(
            group.permissions.values_list(
                "content_type__app_label", "codename"
            )
        )

    def test_editor_group_has_person_name_permissions(self) -> None:
        self.assertTrue(self.keys <= self.keys_of(Group.objects.get(name="Editor")))

    def test_forward_is_idempotent_and_reverse_touches_only_editor(self) -> None:
        editor = Group.objects.get(name="Editor")
        reader = Group.objects.get(name="Čtenář")
        administrator = Group.objects.get(name="Správce")
        reader_before = self.keys_of(reader)
        administrator_before = self.keys_of(administrator)

        self.migration.revoke_editor_person_name_permissions(apps, None)
        self.assertTrue(self.keys.isdisjoint(self.keys_of(editor)))

        self.migration.grant_editor_person_name_permissions(apps, None)
        self.migration.grant_editor_person_name_permissions(apps, None)
        self.assertTrue(self.keys <= self.keys_of(editor))
        self.assertEqual(self.keys_of(reader), reader_before)
        self.assertEqual(self.keys_of(administrator), administrator_before)


class AdministratorPersonNamePermissionMigrationTests(TestCase):
    migration = import_module(
        "accounts.migrations.0011_administrator_person_name_permissions"
    )
    keys = {("people", "add_personname"), ("people", "change_personname")}

    def keys_of(self, group: Group) -> set[tuple[str, str]]:
        return set(
            group.permissions.values_list(
                "content_type__app_label", "codename"
            )
        )

    def test_administrator_group_has_person_name_permissions(self) -> None:
        administrator = Group.objects.get(name="Správce")
        self.assertTrue(self.keys <= self.keys_of(administrator))

    def test_forward_is_idempotent_and_reverse_touches_only_administrator(
        self,
    ) -> None:
        administrator = Group.objects.get(name="Správce")
        editor = Group.objects.get(name="Editor")
        reader = Group.objects.get(name="Čtenář")
        editor_before = self.keys_of(editor)
        reader_before = self.keys_of(reader)

        self.migration.revoke_administrator_person_name_permissions(apps, None)
        self.assertTrue(self.keys.isdisjoint(self.keys_of(administrator)))

        self.migration.grant_administrator_person_name_permissions(apps, None)
        self.migration.grant_administrator_person_name_permissions(apps, None)
        self.assertTrue(self.keys <= self.keys_of(administrator))
        self.assertEqual(self.keys_of(editor), editor_before)
        self.assertEqual(self.keys_of(reader), reader_before)
