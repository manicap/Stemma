from django.db import migrations


PERSON_NAME_PERMISSION_CODENAMES = (
    "add_personname",
    "change_personname",
)


def grant_administrator_person_name_permissions(apps, schema_editor) -> None:
    content_type_model = apps.get_model("contenttypes", "ContentType")
    group_model = apps.get_model("auth", "Group")
    permission_model = apps.get_model("auth", "Permission")

    content_type, _ = content_type_model.objects.get_or_create(
        app_label="people",
        model="personname",
    )
    permissions = tuple(
        permission_model.objects.get_or_create(
            content_type=content_type,
            codename=codename,
            defaults={"name": f"Can {codename.replace('_', ' ')}"},
        )[0]
        for codename in PERSON_NAME_PERMISSION_CODENAMES
    )
    administrator, _ = group_model.objects.get_or_create(name="Správce")
    administrator.permissions.add(*permissions)


def revoke_administrator_person_name_permissions(apps, schema_editor) -> None:
    group_model = apps.get_model("auth", "Group")
    permission_model = apps.get_model("auth", "Permission")
    administrator = group_model.objects.filter(name="Správce").first()
    if administrator is None:
        return
    permissions = permission_model.objects.filter(
        content_type__app_label="people",
        content_type__model="personname",
        codename__in=PERSON_NAME_PERMISSION_CODENAMES,
    )
    administrator.permissions.remove(*permissions)


class Migration(migrations.Migration):
    dependencies = [
        ("accounts", "0010_editor_person_name_permissions"),
        ("people", "0004_name_type_person_name"),
    ]

    operations = [
        migrations.RunPython(
            grant_administrator_person_name_permissions,
            revoke_administrator_person_name_permissions,
        ),
    ]
