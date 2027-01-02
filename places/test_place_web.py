"""Sekce Místa: oprávnění, neprozrazování, zápis, archiv a obnova."""

from importlib import import_module
from unittest.mock import patch

from django.apps import apps
from django.contrib.auth import get_user_model
from django.contrib.auth.models import AnonymousUser, Group
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import connection
from django.test import TestCase, override_settings
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone

from common.choices import AccessLevel, VerificationStatus
from events.models import Event, EventParticipant, EventType, ParticipantRole
from people.models import Person

from .models import Place, PlaceType
from .place_services import PlaceInput, create_place, update_place
from .use_cases import create_visible_place, update_visible_place

HTMX = {"HX-Request": "true"}


class PlaceTestCase(TestCase):
    @classmethod
    def setUpTestData(cls) -> None:
        cls.reader = cls.user("reader", "Čtenář")
        cls.editor = cls.user("editor", "Editor")
        cls.administrator = cls.user("administrator", "Správce")
        cls.inactive = cls.user("inactive", "Správce", is_active=False)
        cls.town = PlaceType.objects.get(code="municipality")

    @staticmethod
    def user(username: str, group: str, **values: object):
        # Bez hesla: testy přihlašují přes force_login a hashování je pomalé.
        user = get_user_model().objects.create_user(
            username=username, **values
        )
        user.groups.add(Group.objects.get(name=group))
        return user

    def place(self, name: str, **values: object) -> Place:
        lifecycle = {
            key: values.pop(key)
            for key in ("archived_at", "deleted_at", "archive_reason")
            if key in values
        }
        place = create_place(data=PlaceInput(name=name, **values))
        if lifecycle:
            Place.objects.filter(pk=place.pk).update(**lifecycle)
            place.refresh_from_db()
        return place

    @staticmethod
    def form_data(**values: object) -> dict[str, object]:
        return {
            "name": "Kutná Hora",
            "place_type": "",
            "parent": "",
            "country": "Česko",
            "description": "",
            "latitude": "",
            "longitude": "",
            "coordinate_precision_m": "",
            "access_level": AccessLevel.PUBLIC,
            "verification_status": VerificationStatus.UNCONFIRMED,
        } | values

    def url(self, name: str, *args: object) -> str:
        return reverse(f"places:{name}", args=args)


class PlaceReadWebTests(PlaceTestCase):
    def test_list_follows_access_level_and_lifecycle(self) -> None:
        self.place("Veřejná")
        self.place("Přihlášená", access_level=AccessLevel.AUTHENTICATED)
        self.place("Omezená", access_level=AccessLevel.RESTRICTED)
        self.place("Archivní", archived_at=timezone.now())
        self.place("Smazaná", deleted_at=timezone.now())
        expected = {
            None: {"Veřejná"},
            self.reader: {"Veřejná", "Přihlášená"},
            self.editor: {"Veřejná", "Přihlášená"},
            self.administrator: {"Veřejná", "Přihlášená", "Omezená"},
        }
        for actor, visible in expected.items():
            with self.subTest(actor=actor):
                self.client.logout()
                if actor:
                    self.client.force_login(actor)
                response = self.client.get(self.url("list"))
                self.assertEqual(
                    {place.name for place in response.context["places"]},
                    visible,
                )
                self.assertNotContains(response, "Archivní")
                self.assertNotContains(response, "Smazaná")

    def test_navigation_links_to_places(self) -> None:
        response = self.client.get(self.url("list"))
        self.assertContains(
            response, f'href="{self.url("list")}" aria-current="page"'
        )

    def test_search_ignores_diacritics_and_case(self) -> None:
        self.place("Kutná Hora")
        self.place("Praha")
        response = self.client.get(self.url("list") + "?q=KUTNA")
        self.assertContains(response, "Kutná Hora")
        self.assertNotContains(response, "Praha")

    def test_detail_omits_hidden_parent_and_usage_without_trace(self) -> None:
        parent = self.place("Tajný kraj", access_level=AccessLevel.ADMIN_ONLY)
        child = self.place("Obec", parent=parent)
        alone = self.place("Obec")
        hidden_parent = self.client.get(self.url("detail", child.pk))
        without_parent = self.client.get(self.url("detail", alone.pk))
        self.assertNotContains(hidden_parent, "Tajný kraj")
        self.assertNotContains(hidden_parent, "Nadřazené místo")
        self.assertEqual(
            hidden_parent.content.replace(b"/%d/" % child.pk, b""),
            without_parent.content.replace(b"/%d/" % alone.pk, b""),
        )
        self.client.force_login(self.administrator)
        response = self.client.get(self.url("detail", child.pk))
        self.assertContains(response, "Tajný kraj")
        self.assertContains(response, self.url("detail", parent.pk))

    def test_archived_parent_keeps_name_but_links_only_for_managers(
        self,
    ) -> None:
        parent = self.place("Starý okres")
        child = self.place("Obec", parent=parent)
        Place.objects.filter(pk=parent.pk).update(archived_at=timezone.now())
        response = self.client.get(self.url("detail", child.pk))
        self.assertContains(response, "Starý okres")
        self.assertNotContains(response, self.url("detail", parent.pk))
        self.client.force_login(self.editor)
        self.assertContains(
            self.client.get(self.url("detail", child.pk)),
            self.url("detail", parent.pk),
        )

    @override_settings(DEBUG=False)
    def test_hidden_deleted_archived_and_missing_share_one_404(self) -> None:
        hidden = self.place("Skrytá", access_level=AccessLevel.RESTRICTED)
        deleted = self.place("Smazaná", deleted_at=timezone.now())
        archived = self.place("Archivní", archived_at=timezone.now())
        self.client.force_login(self.reader)
        responses = [
            self.client.get(self.url("detail", pk))
            for pk in (hidden.pk, deleted.pk, archived.pk, 999_999)
        ]
        self.assertEqual({item.status_code for item in responses}, {404})
        self.assertEqual(
            len({self._without_token(item) for item in responses}), 1
        )

    @staticmethod
    def _without_token(response) -> bytes:
        return b"\n".join(
            line
            for line in response.content.splitlines()
            if b"csrfmiddlewaretoken" not in line
        )

    def test_query_count_does_not_grow(self) -> None:
        self.client.force_login(self.administrator)

        def count(url: str) -> int:
            with CaptureQueriesContext(connection) as queries:
                self.assertEqual(self.client.get(url).status_code, 200)
            return len(queries)

        parent = self.place("Kraj")
        self.place("První", parent=parent, place_type=self.town)
        self.place("Starý", archived_at=timezone.now())
        urls = (self.url("list"), self.url("archive-list"))
        baseline = [count(url) for url in urls]
        for index in range(6):
            self.place(f"M{index}", parent=parent, place_type=self.town)
            self.place(f"A{index}", parent=parent, archived_at=timezone.now())
        self.assertEqual([count(url) for url in urls], baseline)


class PlaceWriteWebTests(PlaceTestCase):
    def test_only_editor_and_administrator_may_write(self) -> None:
        place = self.place("Praha")
        archived = self.place("Stará", archived_at=timezone.now())
        urls = {
            self.url("create"): 403,
            self.url("edit", place.pk): 403,
            self.url("archive", place.pk): 403,
            self.url("archive-list"): 404,
            self.url("restore", archived.pk): 404,
        }
        for actor in (None, self.reader, self.inactive):
            self.client.logout()
            if actor:
                self.client.force_login(actor)
            for url, status in urls.items():
                with self.subTest(actor=actor, url=url):
                    self.assertEqual(self.client.get(url).status_code, status)
                    if url != self.url("archive-list"):
                        self.assertEqual(
                            self.client.post(url, self.form_data()).status_code,
                            status,
                        )
        self.assertEqual(Place.objects.count(), 2)
        for actor in (self.editor, self.administrator):
            self.client.force_login(actor)
            for url in urls:
                with self.subTest(actor=actor, url=url):
                    self.assertEqual(self.client.get(url).status_code, 200)

    def test_create_normalizes_on_server_and_records_author(self) -> None:
        self.client.force_login(self.editor)
        response = self.client.post(
            self.url("create"),
            self.form_data(
                name="  Kutná   Hora ",
                normalized_name="podvrh",
                place_type=self.town.pk,
                latitude="49.948000",
                longitude="15.268000",
                coordinate_precision_m="50",
            ),
        )
        place = Place.objects.get()
        self.assertRedirects(response, self.url("detail", place.pk))
        self.assertEqual(place.name, "Kutná Hora")
        self.assertEqual(place.normalized_name, "kutna hora")
        self.assertEqual(place.created_by, self.editor)
        self.assertEqual(place.place_type, self.town)

    def test_htmx_create_renders_detail_and_errors_are_czech(self) -> None:
        self.client.force_login(self.editor)
        invalid = self.client.post(
            self.url("create"),
            self.form_data(name="", latitude="50"),
            headers=HTMX,
        )
        self.assertTemplateNotUsed(invalid, "places/place_shell.html")
        self.assertContains(invalid, "Toto pole je třeba vyplnit.")
        self.assertContains(invalid, "musí být zadány společně")
        response = self.client.post(
            self.url("create"), self.form_data(), headers=HTMX
        )
        place = Place.objects.get()
        self.assertEqual(
            response.headers["HX-Push-Url"], self.url("detail", place.pk)
        )
        self.assertContains(response, "Místo bylo vytvořeno.")

    def test_access_level_above_own_visibility_is_rejected(self) -> None:
        self.client.force_login(self.editor)
        response = self.client.post(
            self.url("create"),
            self.form_data(access_level=AccessLevel.RESTRICTED),
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn("access_level", response.context["place_form"].errors)
        with self.assertRaises(PermissionDenied):
            create_visible_place(
                data=PlaceInput(name="X", access_level=AccessLevel.RESTRICTED),
                actor=self.editor,
            )
        self.assertFalse(Place.objects.exists())

    def test_parent_choices_hide_and_reject_unavailable_places(self) -> None:
        visible = self.place("Kraj")
        blocked = (
            self.place("Tajný", access_level=AccessLevel.RESTRICTED),
            self.place("Archivní", archived_at=timezone.now()),
            self.place("Smazaný", deleted_at=timezone.now()),
        )
        self.client.force_login(self.editor)
        form = self.client.get(self.url("create")).context["place_form"]
        self.assertEqual(list(form.fields["parent"].queryset), [visible])
        for place in blocked:
            with self.subTest(place=place.name):
                response = self.client.post(
                    self.url("create"), self.form_data(parent=place.pk)
                )
                self.assertIn("parent", response.context["place_form"].errors)
                self.assertNotContains(response, place.name)
                with self.assertRaises(PermissionDenied):
                    create_visible_place(
                        data=PlaceInput(name="X", parent=place),
                        actor=self.editor,
                    )
        self.assertEqual(Place.objects.count(), 4)

    def test_duplicate_needs_confirmation(self) -> None:
        self.place("Kutná Hora", place_type=self.town)
        self.client.force_login(self.editor)
        first = self.client.get(self.url("create"))
        self.assertNotContains(first, "confirm_duplicate")
        warned = self.client.post(
            self.url("create"), self.form_data(name="KUTNÁ hora")
        )
        self.assertContains(warned, "už existuje: Kutná Hora")
        self.assertContains(warned, "Přesto vytvořit")
        self.assertEqual(Place.objects.count(), 1)
        self.client.post(
            self.url("create"),
            self.form_data(name="KUTNÁ hora", confirm_duplicate="on"),
        )
        self.assertEqual(Place.objects.count(), 2)

    def test_duplicate_warning_never_reveals_hidden_place(self) -> None:
        self.place("Kutná Hora", access_level=AccessLevel.ADMIN_ONLY)
        self.place("Kutná Hora", deleted_at=timezone.now())
        self.client.force_login(self.editor)
        response = self.client.post(self.url("create"), self.form_data())
        self.assertEqual(response.status_code, 302)
        self.assertEqual(Place.objects.count(), 3)

    def test_use_case_checks_duplicate_too(self) -> None:
        self.place("Praha")
        with self.assertRaises(ValidationError) as caught:
            create_visible_place(
                data=PlaceInput(name="praha"), actor=self.editor
            )
        self.assertIn("confirm_duplicate", caught.exception.message_dict)

    def test_edit_updates_and_rejects_cycle(self) -> None:
        parent = self.place("Kraj")
        child = self.place("Okres", parent=parent)
        self.client.force_login(self.editor)
        cycle = self.client.post(
            self.url("edit", parent.pk),
            self.form_data(name="Kraj", parent=child.pk),
        )
        self.assertContains(cycle, "Hierarchie míst nesmí obsahovat cyklus.")
        with self.assertRaises(ValidationError):
            update_place(
                place=parent, data=PlaceInput(name="Kraj", parent=child)
            )
        response = self.client.post(
            self.url("edit", child.pk),
            self.form_data(name="Nový okres", parent=parent.pk),
        )
        self.assertRedirects(response, self.url("detail", child.pk))
        child.refresh_from_db()
        self.assertEqual(child.normalized_name, "novy okres")
        self.assertEqual(child.parent, parent)

    def test_edit_keeps_hidden_parent_without_naming_it(self) -> None:
        parent = self.place("Tajný kraj", access_level=AccessLevel.RESTRICTED)
        child = self.place("Okres", parent=parent)
        self.client.force_login(self.editor)
        url = self.url("edit", child.pk)
        self.assertNotContains(self.client.get(url), "Tajný kraj")
        self.client.post(url, self.form_data(name="Okres"))
        child.refresh_from_db()
        self.assertEqual(child.parent, parent)
        self.assertEqual(child.country, "Česko")

    def test_edit_keeps_or_clears_archived_visible_parent(self) -> None:
        parent = self.place("Kraj")
        child = self.place("Okres", parent=parent)
        Place.objects.filter(pk=parent.pk).update(archived_at=timezone.now())
        self.client.force_login(self.editor)
        url = self.url("edit", child.pk)
        self.client.post(url, self.form_data(name="A", parent=parent.pk))
        child.refresh_from_db()
        self.assertEqual((child.name, child.parent), ("A", parent))
        self.client.post(url, self.form_data(name="A"))
        child.refresh_from_db()
        self.assertIsNone(child.parent)

    def test_write_targets_fail_closed(self) -> None:
        hidden = self.place("Skrytá", access_level=AccessLevel.RESTRICTED)
        deleted = self.place("Smazaná", deleted_at=timezone.now())
        archived = self.place("Archivní", archived_at=timezone.now())
        active = self.place("Aktivní")
        self.client.force_login(self.editor)
        targets = [
            (name, place.pk)
            for name in ("edit", "archive", "restore")
            for place in (hidden, deleted)
        ] + [
            ("edit", archived.pk),
            ("archive", archived.pk),
            ("restore", active.pk),
            ("edit", 999_999),
        ]
        for name, pk in targets:
            with self.subTest(name=name, pk=pk):
                url = self.url(name, pk)
                self.assertEqual(self.client.get(url).status_code, 404)
                self.assertEqual(
                    self.client.post(url, self.form_data()).status_code, 404
                )
        with self.assertRaises(Place.DoesNotExist):
            update_visible_place(
                place=hidden, data=PlaceInput(name="X"), actor=self.editor
            )
        with self.assertRaises(PermissionDenied):
            update_visible_place(
                place=active, data=PlaceInput(name="X"), actor=AnonymousUser()
            )

    def test_archive_and_restore_in_both_modes(self) -> None:
        place = self.place("Praha")
        self.client.force_login(self.editor)
        for headers in ({}, HTMX):
            with self.subTest(headers=headers):
                archived = self.client.post(
                    self.url("archive", place.pk),
                    {"reason": " zaniklo "},
                    headers=headers,
                )
                place.refresh_from_db()
                self.assertIsNotNone(place.archived_at)
                self.assertEqual(place.archive_reason, "zaniklo")
                self.assertEqual(place.archived_by, self.editor)
                self.assertContains(
                    self.client.get(self.url("archive-list")), "zaniklo"
                )
                restored = self.client.post(
                    self.url("restore", place.pk), headers=headers
                )
                place.refresh_from_db()
                self.assertIsNone(place.archived_at)
                self.assertEqual(place.archive_reason, "")
                if headers:
                    self.assertContains(archived, "Místo bylo archivováno.")
                    self.assertContains(restored, "Místo bylo obnoveno.")
                else:
                    self.assertRedirects(archived, self.url("list"))
                    self.assertRedirects(restored, self.url("archive-list"))

    def test_unexpected_failure_leaves_no_place(self) -> None:
        with (
            patch(
                "places.place_services._reload_place",
                side_effect=RuntimeError,
            ),
            self.assertRaises(RuntimeError),
        ):
            create_visible_place(
                data=PlaceInput(name="Praha"), actor=self.editor
            )
        self.assertFalse(Place.objects.exists())


class ArchivedPlaceOnEventTests(PlaceTestCase):
    """Archivace místa nesmí zablokovat ani ochudit existující událost."""

    def setUp(self) -> None:
        super().setUp()
        self.person = Person.objects.create(first_name="Anna")
        self.old = self.place("Zaniklá Lhota")
        self.event = Event.objects.create(
            event_type=EventType.objects.get(code="birth"), place=self.old
        )
        EventParticipant.objects.create(
            event=self.event,
            person=self.person,
            role=ParticipantRole.objects.get(code="born_person"),
        )
        Place.objects.filter(pk=self.old.pk).update(
            archived_at=timezone.now()
        )
        self.url_edit = reverse(
            "people:birth-edit", args=(self.person.pk, self.event.pk)
        )

    def event_data(self, **values: object) -> dict[str, object]:
        return {
            "date_text": "",
            "access_level": "public",
            "verification_status": "unconfirmed",
            "place": self.old.pk,
        } | values

    def test_event_keeps_archived_place_but_others_cannot_choose_it(
        self,
    ) -> None:
        self.client.force_login(self.editor)
        self.assertContains(self.client.get(self.url_edit), "Zaniklá Lhota")
        response = self.client.post(
            self.url_edit, self.event_data(description="Doplněno")
        )
        self.assertEqual(response.status_code, 302)
        self.event.refresh_from_db()
        self.assertEqual(self.event.place, self.old)
        self.assertEqual(self.event.description, "Doplněno")
        create_url = reverse("people:death-create", args=(self.person.pk,))
        # Jen panel: karta pod ním místo u uložené události ukazuje dál.
        panel = self.client.get(create_url, headers={"HX-Request": "true"})
        self.assertContains(panel, 'name="place"')
        self.assertNotContains(panel, "Zaniklá Lhota")
        rejected = self.client.post(create_url, self.event_data())
        self.assertIn("place", rejected.context["life_event_form"].errors)


class PlaceCatalogMigrationTests(TestCase):
    types = import_module("places.migrations.0010_initial_place_types")
    permissions = import_module("accounts.migrations.0012_place_permissions")

    def test_system_types_are_present_and_migration_is_idempotent(
        self,
    ) -> None:
        expected = [
            ("region", "Kraj nebo oblast", 10),
            ("district", "Okres", 20),
            ("municipality", "Obec nebo město", 30),
            ("municipality_part", "Část obce", 40),
            ("cemetery", "Hřbitov", 50),
            ("church", "Kostel", 60),
            ("building", "Budova nebo areál", 70),
            ("other", "Jiné místo", 90),
        ]
        self.types.create_initial_place_types(apps, None)
        self.assertEqual(
            list(
                PlaceType.objects.filter(
                    is_system=True, is_active=True
                ).values_list("code", "name", "sort_order")
            ),
            expected,
        )

    def test_reverse_keeps_used_types_and_forward_refuses_collision(
        self,
    ) -> None:
        create_place(
            data=PlaceInput(
                name="Praha",
                place_type=PlaceType.objects.get(code="municipality"),
            )
        )
        self.types.remove_unused_initial_place_types(apps, None)
        self.assertEqual(PlaceType.objects.get().code, "municipality")
        PlaceType.objects.create(code="church", name="Vlastní")
        with self.assertRaises(RuntimeError):
            self.types.create_initial_place_types(apps, None)

    def test_permissions_go_only_to_editor_and_administrator(self) -> None:
        def holders() -> set[str]:
            return set(
                Group.objects.filter(
                    permissions__content_type__app_label="places",
                    permissions__codename__in=("add_place", "change_place"),
                ).values_list("name", flat=True)
            )

        self.assertEqual(holders(), {"Editor", "Správce"})
        self.permissions.revoke_place_permissions(apps, None)
        self.assertEqual(holders(), set())
        self.permissions.grant_place_permissions(apps, None)
        self.permissions.grant_place_permissions(apps, None)
        self.assertEqual(holders(), {"Editor", "Správce"})
