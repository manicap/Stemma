"""Zápis a archiv bydlišť na kartě osoby (docs/06 body 226 až 228)."""

import re
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.auth.models import AnonymousUser, Group, Permission
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import connection
from django.test import TestCase, override_settings
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone

from common.choices import (
    AccessLevel,
    DatePrecision,
    DateQualifier,
    VerificationStatus,
)
from places.models import Place, PlaceType, Residence, ResidenceType
from places.place_services import PlaceInput, create_place
from places.residence_use_cases import create_person_residence
from places.services import ResidenceInput

from .models import Person
from .pdf_exports import get_person_pdf_export

HTMX = {"HX-Request": "true"}


class PlaceRecordTestCase(TestCase):
    """Společná data testů bydlišť a vazeb na hrob."""

    @classmethod
    def setUpTestData(cls) -> None:
        cls.reader = cls.user("reader", "Čtenář")
        cls.editor = cls.user("editor", "Editor")
        cls.other_editor = cls.user("other-editor", "Editor")
        cls.administrator = cls.user("administrator", "Správce")
        cls.inactive = cls.user("inactive", "Správce", is_active=False)
        cls.town = PlaceType.objects.get(code="municipality")
        cls.person = Person.objects.create(
            first_name="Anna", last_name="Nováková"
        )
        cls.other_person = Person.objects.create(
            first_name="Karel", last_name="Cizí"
        )
        cls.place = cls.create_place("Kolín")
        cls.hidden_place = cls.create_place(
            "Tajná osada", access_level=AccessLevel.RESTRICTED
        )
        cls.archived_place = cls.create_place("Zaniklá ves", archived=True)

    @staticmethod
    def user(username: str, group: str, **values: object):
        user = get_user_model().objects.create_user(
            username=username, **values
        )
        user.groups.add(Group.objects.get(name=group))
        return user

    @staticmethod
    def create_place(
        name: str, *, archived: bool = False, **values: object
    ) -> Place:
        place = create_place(data=PlaceInput(name=name, **values))
        if archived:
            Place.objects.filter(pk=place.pk).update(
                archived_at=timezone.now()
            )
            place.refresh_from_db()
        return place

    @staticmethod
    def url(name: str, *args: object) -> str:
        return reverse(f"people:{name}", args=args)

    @staticmethod
    def body(response) -> str:
        """Obsah odpovědi bez CSRF tokenu, který je pokaždé jiný."""

        return re.sub(r'value="\w{64}"', "", response.content.decode())

    def assert_same_404(self, urls, *, missing: str, method: str = "get"):
        """Nedostupné cíle se neliší od neexistujícího."""

        call = getattr(self.client, method)
        expected = call(missing)
        self.assertEqual(expected.status_code, 404)
        for url in urls:
            response = call(url)
            self.assertEqual(response.status_code, 404, url)
            self.assertEqual(self.body(response), self.body(expected))


class ResidenceTestCase(PlaceRecordTestCase):
    @classmethod
    def setUpTestData(cls) -> None:
        super().setUpTestData()
        cls.residence_type = ResidenceType.objects.get(
            code="primary_residence"
        )

    def residence(self, **values: object) -> Residence:
        lifecycle = {
            key: values.pop(key)
            for key in tuple(values)
            if key.startswith(("archive", "delet"))
        }
        values = {
            "person": self.person,
            "residence_type": self.residence_type,
            "address_text": "Dlouhá 1",
            "created_by": self.editor,
        } | values
        return Residence.objects.create(**values, **lifecycle)

    def form_data(self, **values: object) -> dict[str, object]:
        return {
            "residence_type": self.residence_type.pk,
            "place": "",
            "address_text": "Krátká 5",
            "date_precision": DatePrecision.UNKNOWN,
            "date_qualifier": DateQualifier.NONE,
            "start_year": "",
            "start_month": "",
            "start_day": "",
            "end_year": "",
            "end_month": "",
            "end_day": "",
            "original_date_text": "",
            "date_note": "",
            "note": "",
            "access_level": AccessLevel.PUBLIC,
            "verification_status": VerificationStatus.UNCONFIRMED,
        } | values

    @property
    def create_url(self) -> str:
        return self.url("residence-create", self.person.pk)

    def edit_url(self, residence) -> str:
        return self.url("residence-edit", residence.person_id, residence.pk)


class ResidenceWriteTests(ResidenceTestCase):
    def test_permissions_on_get_and_post(self) -> None:
        residence = self.residence()
        for actor, status in (
            (None, 403),
            (self.reader, 403),
            (self.editor, 200),
            (self.administrator, 200),
        ):
            self.client.logout()
            if actor:
                self.client.force_login(actor)
            for url in (self.create_url, self.edit_url(residence)):
                with self.subTest(actor=actor, url=url):
                    self.assertEqual(self.client.get(url).status_code, status)
        self.client.force_login(self.reader)
        for url in (self.create_url, self.edit_url(residence)):
            self.assertEqual(
                self.client.post(url, self.form_data()).status_code, 403
            )
        self.assertEqual(Residence.objects.count(), 1)

    def test_inactive_and_anonymous_actor_cannot_write(self) -> None:
        for actor in (AnonymousUser(), self.inactive):
            with self.subTest(actor=actor), self.assertRaises(
                PermissionDenied
            ):
                create_person_residence(
                    person=self.person,
                    data=ResidenceInput(
                        person=self.person,
                        residence_type=self.residence_type,
                        address_text="Dlouhá 1",
                    ),
                    actor=actor,
                )

    def test_card_offers_only_permitted_actions(self) -> None:
        residence = self.residence()
        card = self.url("residences", self.person.pk)
        actions = (
            self.create_url,
            self.edit_url(residence),
            self.url("residence-archive", self.person.pk, residence.pk),
            self.url("residence-archive-list", self.person.pk),
        )
        response = self.client.get(card)
        for url in actions:
            self.assertNotContains(response, url)
        self.client.force_login(self.editor)
        response = self.client.get(card)
        for url in actions:
            self.assertContains(response, url)

    def test_create_with_range_ignores_forged_person(self) -> None:
        self.client.force_login(self.editor)
        response = self.client.post(
            self.create_url,
            self.form_data(
                place=self.place.pk,
                date_precision=DatePrecision.RANGE,
                start_year=1900,
                end_year=1910,
                person=self.other_person.pk,
            ),
        )
        self.assertRedirects(
            response, self.url("residences", self.person.pk)
        )
        residence = Residence.objects.get()
        self.assertEqual(residence.person, self.person)
        self.assertEqual(residence.place, self.place)
        self.assertEqual(residence.created_by, self.editor)
        self.assertEqual((residence.start_year, residence.end_year), (1900, 1910))

    def test_htmx_create_returns_card_with_message(self) -> None:
        self.client.force_login(self.editor)
        response = self.client.post(
            self.create_url, self.form_data(), headers=HTMX
        )
        self.assertContains(response, "Bydliště bylo přidáno.")
        self.assertContains(response, "Krátká 5")
        self.assertNotContains(response, "<html")
        self.assertEqual(
            response["HX-Push-Url"], self.url("residences", self.person.pk)
        )

    def test_new_place_is_created_with_record_access(self) -> None:
        self.client.force_login(self.administrator)
        self.client.post(
            self.create_url,
            self.form_data(
                address_text="",
                new_place_name="Čáslav",
                new_place_type=self.town.pk,
                access_level=AccessLevel.RESTRICTED,
            ),
        )
        residence = Residence.objects.get()
        self.assertEqual(residence.place.name, "Čáslav")
        self.assertEqual(residence.place.place_type, self.town)
        self.assertEqual(residence.place.access_level, AccessLevel.RESTRICTED)
        self.assertEqual(residence.place.created_by, self.administrator)

    def test_place_choice_errors(self) -> None:
        self.client.force_login(self.editor)
        for values, message in (
            (
                {
                    "place": self.place.pk,
                    "new_place_name": "Čáslav",
                    "new_place_type": self.town.pk,
                },
                "ne obojí",
            ),
            ({"new_place_name": "Čáslav"}, "Vyberte typ nového místa."),
            (
                {"new_place_type": self.town.pk},
                "Zadejte název nového místa.",
            ),
            (
                {
                    "new_place_name": "kolin",
                    "new_place_type": self.town.pk,
                },
                "Přesto vytvořit",
            ),
        ):
            for headers in ({}, HTMX):
                with self.subTest(message=message, htmx=bool(headers)):
                    response = self.client.post(
                        self.create_url,
                        self.form_data(**values),
                        headers=headers,
                    )
                    self.assertContains(response, message)
        self.assertFalse(Residence.objects.exists())
        self.assertFalse(Place.objects.filter(name="Čáslav").exists())

    def test_confirmed_duplicate_place_is_created(self) -> None:
        self.client.force_login(self.editor)
        self.client.post(
            self.create_url,
            self.form_data(
                new_place_name="Kolín",
                new_place_type=self.town.pk,
                confirm_duplicate="on",
            ),
        )
        self.assertNotEqual(Residence.objects.get().place, self.place)

    def test_new_place_requires_place_permission(self) -> None:
        self.editor.groups.clear()
        self.editor.user_permissions.add(
            Permission.objects.get(codename="add_residence")
        )
        self.client.force_login(self.editor)
        self.assertNotContains(self.client.get(self.create_url), "new_place")
        self.client.post(
            self.create_url,
            self.form_data(
                new_place_name="Čáslav", new_place_type=self.town.pk
            ),
        )
        self.assertFalse(Place.objects.filter(name="Čáslav").exists())

    def test_failed_save_leaves_no_orphan_place(self) -> None:
        self.client.force_login(self.editor)
        with patch(
            "places.residence_use_cases.create_residence",
            side_effect=ValidationError({"note": "Selhalo."}),
        ):
            response = self.client.post(
                self.create_url,
                self.form_data(
                    new_place_name="Čáslav", new_place_type=self.town.pk
                ),
            )
        self.assertContains(response, "Selhalo.")
        self.assertFalse(Place.objects.filter(name="Čáslav").exists())

    def test_hidden_and_archived_choices_are_refused(self) -> None:
        self.client.force_login(self.editor)
        page = self.client.get(self.create_url)
        self.assertNotContains(page, "Tajná osada")
        self.assertNotContains(page, "Zaniklá ves")
        self.assertNotContains(page, AccessLevel.ADMIN_ONLY.value)
        for values in (
            {"place": self.hidden_place.pk},
            {"place": self.archived_place.pk},
            {"access_level": AccessLevel.ADMIN_ONLY},
        ):
            with self.subTest(values=values):
                self.assertContains(
                    self.client.post(
                        self.create_url, self.form_data(**values)
                    ),
                    'role="alert"',
                )
        self.assertFalse(Residence.objects.exists())

    def test_missing_place_and_address_is_czech_form_error(self) -> None:
        self.client.force_login(self.editor)
        for headers in ({}, HTMX):
            response = self.client.post(
                self.create_url,
                self.form_data(address_text=""),
                headers=headers,
            )
            self.assertEqual(response.status_code, 200)
            self.assertContains(response, 'role="alert"')
        self.assertFalse(Residence.objects.exists())

    def test_edit_updates_record_and_keeps_author(self) -> None:
        residence = self.residence(place=self.place)
        self.client.force_login(self.administrator)
        self.assertContains(self.client.get(self.edit_url(residence)), "Kolín")
        self.client.post(
            self.edit_url(residence), self.form_data(address_text="Nová 2")
        )
        residence.refresh_from_db()
        self.assertEqual(residence.address_text, "Nová 2")
        self.assertIsNone(residence.place)
        self.assertEqual(residence.created_by, self.editor)

    def test_edit_keeps_own_archived_place(self) -> None:
        residence = self.residence(place=self.archived_place)
        self.client.force_login(self.editor)
        self.assertContains(
            self.client.get(self.edit_url(residence)), "archivované"
        )
        self.client.post(
            self.edit_url(residence),
            self.form_data(place=self.archived_place.pk),
        )
        residence.refresh_from_db()
        self.assertEqual(residence.place, self.archived_place)

    def test_unavailable_records_share_missing_404(self) -> None:
        now = timezone.now()
        hidden = self.residence(access_level=AccessLevel.RESTRICTED)
        deleted = self.residence(deleted_at=now)
        foreign = self.residence(person=self.other_person)
        archived = self.residence(archived_at=now)
        hidden_place = self.residence(place=self.hidden_place)
        self.client.force_login(self.editor)
        for method in ("get", "post"):
            for name in ("residence-edit", "residence-archive"):
                self.assert_same_404(
                    [
                        self.url(name, self.person.pk, record.pk)
                        for record in (
                            hidden, deleted, foreign, archived, hidden_place
                        )
                    ],
                    missing=self.url(name, self.person.pk, 999_999),
                    method=method,
                )
        hidden_place.refresh_from_db()
        self.assertEqual(hidden_place.place, self.hidden_place)
        self.assertIsNone(hidden_place.archived_at)
        self.assertNotContains(
            self.client.get(self.url("residences", self.person.pk)),
            self.edit_url(hidden_place),
        )

    def test_hidden_person_is_404_for_every_action(self) -> None:
        residence = self.residence()
        Person.objects.filter(pk=self.person.pk).update(
            access_level=AccessLevel.RESTRICTED
        )
        self.client.force_login(self.editor)
        for url in (self.create_url, self.edit_url(residence)):
            self.assertEqual(self.client.get(url).status_code, 404)
            self.assertEqual(
                self.client.post(url, self.form_data()).status_code, 404
            )


class ResidenceArchiveTests(ResidenceTestCase):
    def test_archive_and_restore_round_trip(self) -> None:
        residence = self.residence()
        card = self.url("residences", self.person.pk)
        archive = self.url("residence-archive-list", self.person.pk)
        self.client.force_login(self.editor)
        url = self.url("residence-archive", self.person.pk, residence.pk)
        self.assertContains(self.client.get(url), "Dlouhá 1")
        self.assertRedirects(
            self.client.post(url, {"reason": " Omyl "}), card
        )
        residence.refresh_from_db()
        self.assertEqual(residence.archived_by, self.editor)
        self.assertEqual(residence.archive_reason, "Omyl")
        self.assertEqual(residence.created_by, self.editor)
        self.assertNotContains(self.client.get(card), "Dlouhá 1")
        self.assertContains(self.client.get(card), "Archiv (1)")
        self.assertContains(self.client.get(archive), "Důvod archivace: Omyl")

        url = self.url("residence-restore", self.person.pk, residence.pk)
        response = self.client.post(url, headers=HTMX)
        self.assertEqual(response["HX-Push-Url"], archive)
        self.assertContains(response, "Záznam byl obnoven.")
        residence.refresh_from_db()
        self.assertIsNone(residence.archived_at)
        self.assertEqual(residence.archive_reason, "")

    def test_archive_requires_permission(self) -> None:
        residence = self.residence()
        archived = self.residence(archived_at=timezone.now())
        archive = self.url("residence-archive", self.person.pk, residence.pk)
        restore = self.url("residence-restore", self.person.pk, archived.pk)
        listing = self.url("residence-archive-list", self.person.pk)
        for actor in (None, self.reader):
            self.client.logout()
            if actor:
                self.client.force_login(actor)
            with self.subTest(actor=actor):
                self.assertEqual(self.client.post(archive).status_code, 403)
                self.assertEqual(self.client.post(restore).status_code, 404)
                self.assertEqual(self.client.get(listing).status_code, 404)
        residence.refresh_from_db()
        self.assertIsNone(residence.archived_at)

    def test_archive_hides_restricted_and_deleted_records(self) -> None:
        now = timezone.now()
        self.residence(
            archived_at=now,
            access_level=AccessLevel.RESTRICTED,
            address_text="Skrytá 9",
        )
        self.residence(
            archived_at=now, deleted_at=now, address_text="Smazaná 8"
        )
        locked = self.residence(
            archived_at=now, place=self.hidden_place, address_text="Vidět 7"
        )
        self.client.force_login(self.editor)
        response = self.client.get(
            self.url("residence-archive-list", self.person.pk)
        )
        self.assertNotContains(response, "Skrytá 9")
        self.assertNotContains(response, "Smazaná 8")
        self.assertContains(response, "Vidět 7")
        self.assertNotContains(response, "Tajná osada")
        self.assertNotContains(
            response, self.url("residence-restore", self.person.pk, locked.pk)
        )

    def test_summary_archive_contains_residences_and_returns_there(self) -> None:
        residence = self.residence(archived_at=timezone.now())
        summary = self.url("archive", self.person.pk)
        self.client.force_login(self.editor)
        response = self.client.get(summary)
        self.assertContains(response, "Archivovaná bydliště (1)")
        self.assertContains(response, "Dlouhá 1")
        restore = self.url("residence-restore", self.person.pk, residence.pk)
        self.assertRedirects(
            self.client.post(restore, {"next": summary}), summary
        )

    def test_pdf_excludes_archived_and_deleted(self) -> None:
        now = timezone.now()
        self.residence(address_text="Aktivní 1")
        self.residence(address_text="Archivní 2", archived_at=now)
        self.residence(address_text="Smazaná 3", deleted_at=now)
        export = str(
            get_person_pdf_export(
                person_id=self.person.pk, actor=self.administrator
            )
        )
        self.assertIn("Aktivní 1", export)
        self.assertNotIn("Archivní 2", export)
        self.assertNotIn("Smazaná 3", export)

    @override_settings(DEBUG=True)
    def test_query_count_does_not_grow(self) -> None:
        self.client.force_login(self.editor)
        urls = (
            self.url("residences", self.person.pk),
            self.url("residence-archive-list", self.person.pk),
        )

        def fill() -> None:
            self.residence(place=self.place)
            self.residence(place=self.place, archived_at=timezone.now())

        def counts() -> list[int]:
            result = []
            for url in urls:
                with CaptureQueriesContext(connection) as queries:
                    self.assertEqual(self.client.get(url).status_code, 200)
                result.append(len(queries))
            return result

        fill()
        counts()
        baseline = counts()
        for _ in range(4):
            fill()
        self.assertEqual(counts(), baseline)
