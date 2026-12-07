from django.db import migrations


LANGUAGE_VARIANT_NAME_TYPE = {
    "code": "language_variant",
    "name": "Jazyková podoba jména",
    "description": "Podoba jména v jiném jazyce, např. slovenská, maďarská nebo anglická.",
    "sort_order": 35,
}


def create_language_variant_name_type(apps, schema_editor) -> None:
    name_type_model = apps.get_model("people", "NameType")
    name_type_model.objects.update_or_create(
        code=LANGUAGE_VARIANT_NAME_TYPE["code"],
        defaults={
            "name": LANGUAGE_VARIANT_NAME_TYPE["name"],
            "description": LANGUAGE_VARIANT_NAME_TYPE["description"],
            "sort_order": LANGUAGE_VARIANT_NAME_TYPE["sort_order"],
            "is_active": True,
            "is_system": True,
        },
    )


def remove_language_variant_name_type(apps, schema_editor) -> None:
    name_type_model = apps.get_model("people", "NameType")
    name_type_model.objects.filter(
        code=LANGUAGE_VARIANT_NAME_TYPE["code"],
    ).delete()


class Migration(migrations.Migration):

    dependencies = [
        ("people", "0010_person_titles_biography"),
    ]

    operations = [
        migrations.RunPython(
            create_language_variant_name_type,
            remove_language_variant_name_type,
        ),
    ]
