from django.db import migrations


INITIAL_PLACE_TYPES = (
    ("region", "Kraj nebo oblast", 10),
    ("district", "Okres", 20),
    ("municipality", "Obec nebo město", 30),
    ("municipality_part", "Část obce", 40),
    ("cemetery", "Hřbitov", 50),
    ("church", "Kostel", 60),
    ("building", "Budova nebo areál", 70),
    ("other", "Jiné místo", 90),
)
INITIAL_PLACE_TYPE_CODES = tuple(code for code, _, _ in INITIAL_PLACE_TYPES)


def create_initial_place_types(apps, schema_editor) -> None:
    place_type_model = apps.get_model("places", "PlaceType")
    conflicting_codes = tuple(
        place_type_model.objects.filter(
            code__in=INITIAL_PLACE_TYPE_CODES,
            is_system=False,
        )
        .order_by("code")
        .values_list("code", flat=True)
    )
    if conflicting_codes:
        raise RuntimeError(
            "Systémové kódy typů míst kolidují s uživatelskými záznamy: "
            f"{', '.join(conflicting_codes)}."
        )
    for code, name, sort_order in INITIAL_PLACE_TYPES:
        place_type_model.objects.update_or_create(
            code=code,
            defaults={
                "name": name,
                "sort_order": sort_order,
                "is_active": True,
                "is_system": True,
            },
        )


def remove_unused_initial_place_types(apps, schema_editor) -> None:
    """Odstraň jen nepoužité systémové typy; použité chrání data míst."""

    apps.get_model("places", "PlaceType").objects.filter(
        code__in=INITIAL_PLACE_TYPE_CODES,
        is_system=True,
        places__isnull=True,
    ).delete()


class Migration(migrations.Migration):
    dependencies = [
        ("places", "0009_persongravesite"),
    ]

    operations = [
        migrations.RunPython(
            create_initial_place_types,
            remove_unused_initial_place_types,
        ),
    ]
