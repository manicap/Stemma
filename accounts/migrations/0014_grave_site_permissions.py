from django.db import migrations


GROUP_NAMES = ("Editor", "Správce")
GRAVE_SITE_PERMISSIONS = {
    "gravesite": ("add_gravesite", "change_gravesite"),
    "persongravesite": ("add_persongravesite", "change_persongravesite"),
}


def grant_grave_site_permissions(apps, schema_editor) -> None:
    content_type_model = apps.get_model("contenttypes", "ContentType")
    group_model = apps.get_model("auth", "Group")
    permission_model = apps.get_model("auth", "Permission")

    permissions = []
    for model, codenames in GRAVE_SITE_PERMISSIONS.items():
        content_type, _ = content_type_model.objects.get_or_create(
            app_label="places",
            model=model,
        )
        for codename in codenames:
            permission, _ = permission_model.objects.get_or_create(
                content_type=content_type,
                codename=codename,
                defaults={"name": f"Can {codename.replace('_', ' ')}"},
            )
            permissions.append(permission)
    for name in GROUP_NAMES:
        group, _ = group_model.objects.get_or_create(name=name)
        group.permissions.add(*permissions)


def revoke_grave_site_permissions(apps, schema_editor) -> None:
    group_model = apps.get_model("auth", "Group")
    permission_model = apps.get_model("auth", "Permission")
    permissions = [
        permission
        for model, codenames in GRAVE_SITE_PERMISSIONS.items()
        for permission in permission_model.objects.filter(
            content_type__app_label="places",
            content_type__model=model,
            codename__in=codenames,
        )
    ]
    for group in group_model.objects.filter(name__in=GROUP_NAMES):
        group.permissions.remove(*permissions)


class Migration(migrations.Migration):
    dependencies = [
        ("accounts", "0013_residence_permissions"),
    ]

    operations = [
        migrations.RunPython(
            grant_grave_site_permissions,
            revoke_grave_site_permissions,
        ),
    ]
