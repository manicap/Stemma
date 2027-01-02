"""Výchozí kategorie a role příloh pro prázdné číselníky.

Bez nich nejde na kartě osoby nahrát žádná příloha. Tabulka, ve které už něco
je, zůstává beze změny. Návrat migrace nic nemaže, protože hodnoty mohou
používat uložené přílohy.
"""

from django.db import migrations

CATEGORIES = (
    ("default_photo", "Fotografie", 10),
    ("default_document", "Dokument", 20),
)
ROLES = (("default_attachment", "Příloha", 10),)


def fill_empty_lookups(apps, schema_editor) -> None:
    for model_name, rows in (
        ("AttachmentCategory", CATEGORIES),
        ("AttachmentRole", ROLES),
    ):
        manager = apps.get_model("materials", model_name).objects.using(
            schema_editor.connection.alias
        )
        if manager.exists():
            continue
        for code, name, sort_order in rows:
            manager.create(code=code, name=name, sort_order=sort_order)


class Migration(migrations.Migration):
    dependencies = [
        ("materials", "0010_attachment_access_requests_and_grants"),
    ]

    operations = [
        migrations.RunPython(fill_empty_lookups, migrations.RunPython.noop),
    ]
