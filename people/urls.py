from django.urls import path

from events.life_events import LIFE_EVENT_KINDS

from . import (
    event_participant_views,
    family_views,
    grave_site_views,
    marriage_views,
    name_views,
    person_panel,
    place_record_views,
    residence_views,
    views,
)

app_name = "people"


def _life_event_paths():
    for kind in LIFE_EVENT_KINDS:
        yield path(
            f"<int:person_id>/udalosti/{kind.slug}/pridat/",
            marriage_views.person_shared_event_create
            if kind.shared
            else views.person_life_event_create,
            {"event_type_code": kind.code},
            name=f"{kind.url_name}-create",
        )
        yield path(
            f"<int:person_id>/udalosti/{kind.slug}/<int:event_id>/upravit/",
            views.person_life_event_edit,
            {"event_type_code": kind.code},
            name=f"{kind.url_name}-edit",
        )


def _record_lifecycle_paths(prefix: str, kind: str):
    """Archiv, obnova a smazání bydlišť a vazeb osoby na hrob."""

    base = f"<int:person_id>/{prefix}/"
    yield path(
        f"{base}archiv/",
        place_record_views.place_record_archive_list,
        {"kind": kind},
        name=f"{kind}-archive-list",
    )
    for mode, route in (
        ("archive", "<int:record_id>/archivovat/"),
        ("restore", "archiv/<int:record_id>/obnovit/"),
        ("trash", "<int:record_id>/smazat/"),
    ):
        yield path(
            f"{base}{route}",
            place_record_views.place_record_lifecycle,
            {"kind": kind, "mode": mode},
            name=f"{kind}-{mode}",
        )


urlpatterns = [
    path("", views.person_index, name="index"),
    path("vysledky/", views.person_search_results, name="search-results"),
    path("nova/", views.person_create, name="create"),
    path("<int:person_id>/", views.person_detail, name="detail"),
    path(
        "<int:person_id>/export/pdf/",
        views.person_pdf_export,
        name="pdf-export",
    ),
    path(
        "<int:person_id>/jmena/pridat/",
        name_views.person_name_create,
        name="name-create",
    ),
    path(
        "<int:person_id>/jmena/archiv/",
        name_views.person_name_archive_list,
        name="name-archive-list",
    ),
    path(
        "<int:person_id>/jmena/archiv/<int:name_id>/obnovit/",
        name_views.person_name_restore,
        name="name-restore",
    ),
    path(
        "<int:person_id>/jmena/<int:name_id>/upravit/",
        name_views.person_name_edit,
        name="name-edit",
    ),
    path(
        "<int:person_id>/jmena/<int:name_id>/archivovat/",
        name_views.person_name_archive,
        name="name-archive",
    ),
    path(
        "<int:person_id>/archiv/",
        views.person_archive,
        name="archive",
    ),
    path(
        "<int:person_id>/pridat/",
        person_panel.person_add,
        name="add",
    ),
    *(
        path(
            f"<int:person_id>/rodina/{slug}/",
            family_views.person_family_create,
            {"kind": kind},
            name=f"family-{kind}",
        )
        for kind, slug in (
            ("mother", "matka"),
            ("father", "otec"),
            ("child", "dite"),
            ("spouse", "manzel"),
            ("sibling", "sourozenec"),
        )
    ),
    path(
        "<int:person_id>/vztahy/",
        views.person_relationships,
        name="relationships",
    ),
    path(
        "<int:person_id>/vztahy/rodic/pridat/",
        views.person_relationship_create,
        {"kind": "parent"},
        name="relationship-create-parent",
    ),
    path(
        "<int:person_id>/vztahy/dite/pridat/",
        views.person_relationship_create,
        {"kind": "child"},
        name="relationship-create-child",
    ),
    path(
        "<int:person_id>/vztahy/partner/pridat/",
        views.person_relationship_create,
        {"kind": "partner"},
        name="relationship-create-partner",
    ),
    path(
        "<int:person_id>/vztahy/porucnik/pridat/",
        views.person_relationship_create,
        {"kind": "guardian"},
        name="relationship-create-guardian",
    ),
    path(
        "<int:person_id>/vztahy/sourozenec/pridat/",
        views.person_relationship_create,
        {"kind": "sibling"},
        name="relationship-create-sibling",
    ),
    path(
        "<int:person_id>/vztahy/pritel/pridat/",
        views.person_relationship_create,
        {"kind": "friend"},
        name="relationship-create-friend",
    ),
    path(
        "<int:person_id>/vztahy/jina/pridat/",
        views.person_relationship_create,
        {"kind": "other"},
        name="relationship-create-other",
    ),
    path(
        "<int:person_id>/vztahy/archiv/",
        views.person_relationship_archive_list,
        name="relationship-archive-list",
    ),
    path(
        "<int:person_id>/vztahy/<int:relationship_id>/archivovat/",
        views.person_relationship_archive,
        name="relationship-archive",
    ),
    path(
        "<int:person_id>/vztahy/<int:relationship_id>/smazat/",
        views.person_relationship_trash,
        name="relationship-trash",
    ),
    path(
        "<int:person_id>/vztahy/archiv/<int:relationship_id>/obnovit/",
        views.person_relationship_restore,
        name="relationship-restore",
    ),
    path(
        "<int:person_id>/vztahy/<int:relationship_id>/upravit/",
        views.person_relationship_edit,
        name="relationship-edit",
    ),
    path(
        "<int:person_id>/udalosti/",
        views.person_events,
        name="events",
    ),
    path(
        "<int:person_id>/udalosti/<int:event_id>/",
        views.person_event_detail,
        name="event-detail",
    ),
    path(
        "<int:person_id>/udalosti/<int:event_id>/ucastnici/pridat/",
        event_participant_views.person_event_participant_add,
        name="event-participant-add",
    ),
    path(
        "<int:person_id>/udalosti/<int:event_id>/ucastnici/"
        "<int:participant_id>/upravit/",
        event_participant_views.person_event_participant_edit,
        name="event-participant-edit",
    ),
    path(
        "<int:person_id>/udalosti/<int:event_id>/ucastnici/"
        "<int:participant_id>/odebrat/",
        event_participant_views.person_event_participant_remove,
        name="event-participant-remove",
    ),
    path(
        "<int:person_id>/udalosti/archiv/",
        views.person_event_archive_list,
        name="event-archive-list",
    ),
    path(
        "<int:person_id>/udalosti/<int:event_id>/archivovat/",
        views.person_event_archive,
        name="event-archive",
    ),
    path(
        "<int:person_id>/udalosti/<int:event_id>/smazat/",
        views.person_event_trash,
        name="event-trash",
    ),
    path(
        "<int:person_id>/udalosti/archiv/<int:event_id>/obnovit/",
        views.person_event_restore,
        name="event-restore",
    ),
    *_life_event_paths(),
    path(
        "<int:person_id>/bydliste/",
        views.person_residences,
        name="residences",
    ),
    path(
        "<int:person_id>/bydliste/pridat/",
        residence_views.person_residence_create,
        name="residence-create",
    ),
    path(
        "<int:person_id>/bydliste/<int:record_id>/upravit/",
        residence_views.person_residence_edit,
        name="residence-edit",
    ),
    *_record_lifecycle_paths("bydliste", "residence"),
    path(
        "<int:person_id>/hrobova-mista/pridat/",
        grave_site_views.person_grave_site_create,
        name="grave-link-create",
    ),
    path(
        "<int:person_id>/hrobova-mista/pripojit/",
        grave_site_views.person_grave_site_picker,
        name="grave-link-picker",
    ),
    path(
        "<int:person_id>/hrobova-mista/pripojit/<int:grave_site_id>/",
        grave_site_views.person_grave_site_attach,
        name="grave-link-attach",
    ),
    path(
        "<int:person_id>/hrobova-mista/<int:record_id>/upravit/",
        grave_site_views.person_grave_link_edit,
        name="grave-link-edit",
    ),
    path(
        "<int:person_id>/hrobova-mista/<int:record_id>/hrob/upravit/",
        grave_site_views.person_grave_site_edit,
        name="grave-link-site-edit",
    ),
    *_record_lifecycle_paths("hrobova-mista", "grave-link"),
    path(
        "<int:person_id>/hrobova-mista/",
        views.person_grave_sites,
        name="grave-sites",
    ),
    path(
        "<int:person_id>/materialy/",
        views.person_materials,
        name="materials",
    ),
    path(
        "<int:person_id>/materialy/pridat/",
        views.person_material_attachment_create,
        name="material-attachment-create",
    ),
    path(
        "<int:person_id>/zdravi/",
        views.person_health,
        name="health",
    ),
    path(
        "<int:person_id>/zdravi/archiv/",
        views.person_health_archive,
        name="health-archive",
    ),
    path(
        "<int:person_id>/zdravi/<int:health_record_id>/",
        views.person_health_record_detail,
        name="health-record-detail",
    ),
    path(
        "<int:person_id>/zdravi/novy/",
        views.person_health_record_create,
        name="health-record-create",
    ),
    path(
        "<int:person_id>/zdravi/<int:health_record_id>/upravit/",
        views.person_health_record_edit,
        name="health-record-edit",
    ),
    path(
        "<int:person_id>/zdravi/<int:health_record_id>/archivovat/",
        views.person_health_record_archive,
        name="health-record-archive",
    ),
    path(
        "<int:person_id>/zdravi/<int:health_record_id>/obnovit/",
        views.person_health_record_restore,
        name="health-record-restore",
    ),
    path(
        "<int:person_id>/zdravi/<int:health_record_id>/odstranit/",
        views.person_health_record_soft_delete,
        name="health-record-soft-delete",
    ),
    path(
        "<int:person_id>/upravit/",
        views.person_edit,
        name="edit",
    ),
]
