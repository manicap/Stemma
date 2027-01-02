"""Výchozí hodnoty číselníků příloh."""

from importlib import import_module
from types import SimpleNamespace

from django.apps import apps
from django.db import connection
from django.test import TestCase

from .models import AttachmentCategory, AttachmentRole

migration = import_module(
    "materials.migrations.0011_default_attachment_lookups"
)
# Migrace z editoru čte jen spojení.
EDITOR = SimpleNamespace(connection=connection)


class DefaultAttachmentLookupTests(TestCase):
    def run_migration(self) -> None:
        migration.fill_empty_lookups(apps, EDITOR)

    def names(self, model) -> list[str]:
        return list(
            model.objects.order_by("sort_order").values_list("name", flat=True)
        )

    def test_fresh_database_has_usable_values(self) -> None:
        self.assertEqual(
            self.names(AttachmentCategory), ["Fotografie", "Dokument"]
        )
        self.assertEqual(self.names(AttachmentRole), ["Příloha"])
        for model in (AttachmentCategory, AttachmentRole):
            self.assertFalse(
                model.objects.exclude(is_active=True, is_system=False).exists()
            )

    def test_each_empty_table_is_filled_on_its_own(self) -> None:
        AttachmentCategory.objects.all().delete()
        AttachmentRole.objects.all().delete()
        AttachmentCategory.objects.create(
            code="own", name="Vlastní", is_active=False
        )
        before = AttachmentCategory.objects.values().get()
        self.run_migration()
        self.assertEqual(AttachmentCategory.objects.values().get(), before)
        self.assertEqual(self.names(AttachmentRole), ["Příloha"])

    def test_repeated_run_and_reverse_change_nothing(self) -> None:
        self.run_migration()
        self.assertEqual(AttachmentCategory.objects.count(), 2)
        self.assertEqual(AttachmentRole.objects.count(), 1)
        operation = migration.Migration.operations[0]
        self.assertTrue(operation.reversible)
        operation.reverse_code(apps, EDITOR)
        self.assertEqual(AttachmentCategory.objects.count(), 2)
        self.assertEqual(AttachmentRole.objects.count(), 1)
