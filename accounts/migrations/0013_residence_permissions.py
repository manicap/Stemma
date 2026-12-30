from django.db import migrations


GROUP_NAMES = ("Editor", "Správce")
RESIDENCE_PERMISSION_CODENAMES = ("add_residence", "change_residence")


def grant_residence_permissions(apps, schema_editor) -> None:
    content_type_model = apps.get_model("contenttypes", "ContentType")
    group_model = apps.get_model("auth", "Group")
    permission_model = apps.get_model("auth", "Permission")

    content_type, _ = content_type_model.objects.get_or_create(
        app_label="places",
        model="residence",
    )
    permissions = tuple(
        permission_model.objects.get_or_create(
            content_type=content_type,
            codename=codename,
            defaults={"name": f"Can {codename.replace('_', ' ')}"},
        )[0]
        for codename in RESIDENCE_PERMISSION_CODENAMES
    )
    for name in GROUP_NAMES:
        group, _ = group_model.objects.get_or_create(name=name)
        group.permissions.add(*permissions)


def revoke_residence_permissions(apps, schema_editor) -> None:
    group_model = apps.get_model("auth", "Group")
    permission_model = apps.get_model("auth", "Permission")
    permissions = tuple(
        permission_model.objects.filter(
            content_type__app_label="places",
            content_type__model="residence",
            codename__in=RESIDENCE_PERMISSION_CODENAMES,
        )
    )
    for group in group_model.objects.filter(name__in=GROUP_NAMES):
        group.permissions.remove(*permissions)


class Migration(migrations.Migration):
    dependencies = [
        ("accounts", "0012_place_permissions"),
        ("places", "0010_initial_place_types"),
    ]

    operations = [
        migrations.RunPython(
            grant_residence_permissions,
            revoke_residence_permissions,
        ),
    ]
