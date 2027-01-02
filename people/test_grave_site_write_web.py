"""Zápis a archiv hrobových míst osoby (docs/06 body 227, 230 až 233)."""

from unittest.mock import patch

from django.contrib.auth.models import AnonymousUser
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import connection
from django.test import override_settings
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from common.choices import AccessLevel, VerificationStatus
from events.models import Event, EventParticipant, EventType, ParticipantRole
from places.choices import GraveSiteStatus
from places.grave_use_cases import (
    create_person_grave_link,
    restore_person_grave_link,
)
from places.models import (
    GraveSite,
    GraveSiteType,
    PersonGraveSite,
    PersonGraveSiteRole,
    Place,
)
from places.services import PersonGraveSiteInput

from .models import Person
from .pdf_exports import get_person_pdf_export
from .test_residence_write_web import HTMX, PlaceRecordTestCase

SHARED_REFUSAL = "nemáte přístup ke všem souvisejícím záznamům"


class GraveTestCase(PlaceRecordTestCase):
    @classmethod
    def setUpTestData(cls) -> None:
        super().setUpTestData()
        cls.grave_type = GraveSiteType.objects.get(code="grave")
        cls.role = PersonGraveSiteRole.objects.get(code="buried")
        cls.other_role = PersonGraveSiteRole.objects.get(code="urn_placed")

    def grave(self, **values: object) -> GraveSite:
        return GraveSite.objects.create(
            **{
                "grave_site_type": self.grave_type,
                "cemetery_name": "Městský hřbitov",
                "created_by": self.editor,
            }
            | values
        )

    def link(self, grave=None, **values: object) -> PersonGraveSite:
        return PersonGraveSite.objects.create(
            **{
                "person": self.person,
                "grave_site": grave or self.grave(),
                "role": self.role,
                "created_by": self.editor,
            }
            | values
        )

    def site_data(self, **values: object) -> dict[str, object]:
        return {
            "grave_site_type": self.grave_type.pk,
            "status": GraveSiteStatus.EXISTING,
            "place": "",
            "cemetery_name": "Lesní hřbitov",
            "location_text": "",
            "section": "A",
            "row": "3",
            "grave_number": "27",
            "inscription": "",
            "latitude": "",
            "longitude": "",
            "note": "",
            "access_level": AccessLevel.PUBLIC,
            "verification_status": VerificationStatus.UNCONFIRMED,
        } | values

    def new_data(self, **values: object) -> dict[str, object]:
        return self.site_data(role=self.role.pk, link_note="") | values

    def link_data(self, **values: object) -> dict[str, object]:
        return {
            "role": self.role.pk,
            "note": "",
            "access_level": AccessLevel.PUBLIC,
            "verification_status": VerificationStatus.UNCONFIRMED,
        } | values

    @property
    def card(self) -> str:
        return self.url("grave-sites", self.person.pk)

    @property
    def create_url(self) -> str:
        return self.url("grave-link-create", self.person.pk)

    @property
    def picker_url(self) -> str:
        return self.url("grave-link-picker", self.person.pk)

    def attach_url(self, grave) -> str:
        return self.url("grave-link-attach", self.person.pk, grave.pk)

    def link_url(self, name: str, link) -> str:
        return self.url(f"grave-link-{name}", self.person.pk, link.pk)


class GraveWriteTests(GraveTestCase):
    def test_permissions_on_get_and_post(self) -> None:
        link = self.link()
        urls = (
            self.create_url,
            self.picker_url,
            self.attach_url(link.grave_site),
            self.link_url("edit", link),
            self.link_url("site-edit", link),
            self.link_url("archive", link),
        )
        for actor, status in (
            (None, 403),
            (self.reader, 403),
            (self.editor, 200),
            (self.administrator, 200),
        ):
            self.client.logout()
            if actor:
                self.client.force_login(actor)
            # Přidání nabízí výběr v panelu, úpravy karta.
            offered = (
                self.client.get(self.card).content.decode()
                + self.client.get(
                    self.url("add", self.person.pk), headers=HTMX
                ).content.decode()
            )
            for url in urls:
                with self.subTest(actor=actor, url=url):
                    self.assertEqual(self.client.get(url).status_code, status)
                    if status == 403 and url != self.picker_url:
                        self.assertEqual(
                            self.client.post(url, self.new_data()).status_code,
                            403,
                        )
                    if url != self.attach_url(link.grave_site):
                        self.assertEqual(
                            f'href="{url}"' in offered,
                            status == 200,
                        )
        self.assertEqual(PersonGraveSite.objects.count(), 1)

    def test_inactive_and_anonymous_actor_cannot_write(self) -> None:
        grave = self.grave()
        for actor in (AnonymousUser(), self.inactive):
            with self.subTest(actor=actor), self.assertRaises(
                PermissionDenied
            ):
                create_person_grave_link(
                    person=self.person,
                    grave_site=grave,
                    data=PersonGraveSiteInput(
                        person=self.person, grave_site=grave, role=self.role
                    ),
                    actor=actor,
                )

    def test_new_grave_with_new_place_shares_access(self) -> None:
        self.client.force_login(self.administrator)
        response = self.client.post(
            self.create_url,
            self.new_data(
                new_place_name="Čáslav",
                new_place_type=self.town.pk,
                access_level=AccessLevel.RESTRICTED,
                link_note="Rodinný hrob",
                note="Kamenný kříž",
                person=self.other_person.pk,
            ),
        )
        self.assertRedirects(response, self.card)
        link = PersonGraveSite.objects.get()
        grave = link.grave_site
        self.assertEqual(link.person, self.person)
        self.assertEqual(link.note, "Rodinný hrob")
        self.assertEqual(grave.note, "Kamenný kříž")
        for record in (link, grave, grave.place):
            self.assertEqual(record.access_level, AccessLevel.RESTRICTED)
            self.assertEqual(record.created_by, self.administrator)

    def test_failure_leaves_no_orphan_grave_or_place(self) -> None:
        self.client.force_login(self.editor)
        with patch(
            "places.grave_use_cases.create_person_grave_site",
            side_effect=ValidationError({"role": "Selhalo."}),
        ):
            response = self.client.post(
                self.create_url,
                self.new_data(
                    new_place_name="Čáslav", new_place_type=self.town.pk
                ),
            )
        self.assertContains(response, "Selhalo.")
        self.assertFalse(GraveSite.objects.exists())
        self.assertFalse(Place.objects.filter(name="Čáslav").exists())

    def test_new_grave_form_errors_are_czech_in_both_modes(self) -> None:
        self.client.force_login(self.editor)
        for values, message in (
            ({"cemetery_name": ""}, "musí mít uvedenou lokalitu"),
            ({"latitude": "50"}, "musí být zadány společně"),
            ({"role": ""}, "Toto pole"),
            (
                {
                    "place": self.place.pk,
                    "new_place_name": "Čáslav",
                    "new_place_type": self.town.pk,
                },
                "ne obojí",
            ),
        ):
            for headers in ({}, HTMX):
                with self.subTest(message=message, htmx=bool(headers)):
                    response = self.client.post(
                        self.create_url,
                        self.new_data(**values),
                        headers=headers,
                    )
                    self.assertContains(response, message)
                    self.assertContains(response, 'role="alert"')
        self.assertFalse(GraveSite.objects.exists())

    def test_forged_place_and_access_are_refused(self) -> None:
        self.client.force_login(self.editor)
        page = self.client.get(self.create_url)
        for text in ("Tajná osada", "Zaniklá ves", AccessLevel.ADMIN_ONLY.value):
            self.assertNotContains(page, text)
        for values in (
            {"place": self.hidden_place.pk},
            {"place": self.archived_place.pk},
            {"access_level": AccessLevel.ADMIN_ONLY},
        ):
            with self.subTest(values=values):
                self.assertContains(
                    self.client.post(self.create_url, self.new_data(**values)),
                    'role="alert"',
                )
        self.assertFalse(GraveSite.objects.exists())

    def funeral(self, **values: object) -> Event:
        event = Event.objects.create(
            event_type=EventType.objects.get(code="funeral"), **values
        )
        EventParticipant.objects.create(
            event=event,
            person=self.person,
            role=ParticipantRole.objects.get(code="deceased_person"),
        )
        return event

    def test_place_is_prefilled_from_visible_funeral(self) -> None:
        self.client.force_login(self.editor)
        selected = f'<option value="{self.place.pk}" selected>'
        self.assertNotContains(self.client.get(self.create_url), selected)
        event = self.funeral(place=self.place)
        self.assertContains(self.client.get(self.create_url), selected)
        self.client.post(self.create_url, self.new_data())
        self.assertIsNone(GraveSite.objects.get().place)
        for changes in (
            {"access_level": AccessLevel.RESTRICTED},
            {"archived_at": timezone.now()},
            {"deleted_at": timezone.now()},
            {"place": self.hidden_place},
            {"place": self.archived_place},
        ):
            with self.subTest(changes=changes):
                original = {name: getattr(event, name) for name in changes}
                Event.objects.filter(pk=event.pk).update(**changes)
                page = self.client.get(self.create_url, headers=HTMX)
                self.assertContains(page, "new_place_name")
                self.assertNotContains(page, selected)
                self.assertNotContains(page, "Tajná osada")
                self.assertNotContains(page, "Zaniklá ves")
                Event.objects.filter(pk=event.pk).update(**original)

    def test_picker_searches_all_parts_without_diacritics(self) -> None:
        self.grave(
            cemetery_name="Olšanské hřbitovy",
            location_text="U zdi",
            section="Q7",
            row="R8",
            grave_number="N9",
        )
        self.grave(cemetery_name="Jiný hřbitov", place=self.hidden_place)
        self.client.force_login(self.editor)
        for query in ("olsanske", "u zdi", "q7", "r8", "n9", "n9 olsan"):
            with self.subTest(query=query):
                response = self.client.get(self.picker_url, {"hledat": query})
                self.assertContains(response, "Olšanské hřbitovy")
                self.assertNotContains(response, "Jiný hřbitov")
        for query in ("neexistuje", "tajna osada"):
            self.assertContains(
                self.client.get(
                    self.picker_url, {"hledat": query}, headers=HTMX
                ),
                "Žádné hrobové místo neodpovídá hledání.",
            )
        self.assertNotContains(self.client.get(self.picker_url), "Tajná osada")

    def test_picker_and_server_refuse_unavailable_graves(self) -> None:
        now = timezone.now()
        graves = (
            self.grave(
                cemetery_name="Skrytý", access_level=AccessLevel.RESTRICTED
            ),
            self.grave(cemetery_name="Archivní", archived_at=now),
            self.grave(cemetery_name="Smazaný", deleted_at=now),
        )
        self.client.force_login(self.editor)
        page = self.client.get(self.picker_url)
        for grave in graves:
            self.assertNotContains(page, grave.cemetery_name)
        for method in ("get", "post"):
            self.assert_same_404(
                [self.attach_url(grave) for grave in graves],
                missing=self.url(
                    "grave-link-attach", self.person.pk, 999_999
                ),
                method=method,
            )

    def test_attach_existing_grave(self) -> None:
        grave = self.grave()
        self.link(grave, person=self.other_person)
        self.client.force_login(self.editor)
        self.assertContains(
            self.client.get(self.attach_url(grave)), "Městský hřbitov"
        )
        response = self.client.post(
            self.attach_url(grave), self.link_data(note="Vnučka"), headers=HTMX
        )
        self.assertContains(response, "Osoba byla připojena")
        self.assertEqual(response["HX-Push-Url"], self.card)
        self.assertEqual(GraveSite.objects.count(), 1)
        self.assertEqual(
            PersonGraveSite.objects.get(person=self.person).note, "Vnučka"
        )

    def test_duplicate_triple_is_refused(self) -> None:
        grave = self.grave()
        link = self.link(grave)
        self.client.force_login(self.editor)
        url = self.attach_url(grave)
        self.assertContains(
            self.client.post(url, self.link_data()), "aktivní vazbu se stejnou"
        )
        PersonGraveSite.objects.filter(pk=link.pk).update(
            archived_at=timezone.now()
        )
        self.assertContains(
            self.client.post(url, self.link_data()),
            "je v archivu; obnovte ji",
        )
        PersonGraveSite.objects.filter(pk=link.pk).update(
            deleted_at=timezone.now()
        )
        self.assertRedirects(
            self.client.post(url, self.link_data()), self.card
        )
        self.assertRedirects(
            self.client.post(url, self.link_data(role=self.other_role.pk)),
            self.card,
        )

    def test_duplicate_is_refused_on_edit(self) -> None:
        grave = self.grave()
        self.link(grave)
        link = self.link(grave, role=self.other_role)
        self.client.force_login(self.editor)
        url = self.link_url("edit", link)
        self.assertContains(
            self.client.post(url, self.link_data()), "aktivní vazbu se stejnou"
        )
        link.refresh_from_db()
        self.assertEqual(link.role, self.other_role)
        self.assertRedirects(
            self.client.post(
                url, self.link_data(role=self.other_role.pk, note="Nová")
            ),
            self.card,
        )

    def test_link_edit_does_not_change_grave(self) -> None:
        grave = self.grave(section="B")
        link = self.link(grave)
        self.client.force_login(self.administrator)
        self.client.post(
            self.link_url("edit", link),
            self.link_data(
                role=self.other_role.pk,
                access_level=AccessLevel.RESTRICTED,
                section="Z",
            ),
        )
        link.refresh_from_db()
        grave.refresh_from_db()
        self.assertEqual(link.role, self.other_role)
        self.assertEqual(link.access_level, AccessLevel.RESTRICTED)
        self.assertEqual(link.created_by, self.editor)
        self.assertEqual(grave.section, "B")
        self.assertEqual(grave.access_level, AccessLevel.PUBLIC)

    def test_unavailable_links_share_missing_404(self) -> None:
        now = timezone.now()
        links = (
            self.link(access_level=AccessLevel.RESTRICTED),
            self.link(self.grave(access_level=AccessLevel.RESTRICTED)),
            self.link(self.grave(deleted_at=now)),
            self.link(deleted_at=now),
            self.link(archived_at=now),
            self.link(person=self.other_person),
        )
        self.client.force_login(self.editor)
        for name in ("edit", "site-edit", "archive"):
            for method in ("get", "post"):
                self.assert_same_404(
                    [self.link_url(name, link) for link in links],
                    missing=self.url(
                        f"grave-link-{name}", self.person.pk, 999_999
                    ),
                    method=method,
                )

    def test_hidden_person_is_404_for_every_action(self) -> None:
        link = self.link()
        Person.objects.filter(pk=self.person.pk).update(
            access_level=AccessLevel.RESTRICTED
        )
        self.client.force_login(self.editor)
        for url in (
            self.create_url,
            self.picker_url,
            self.attach_url(link.grave_site),
            self.link_url("site-edit", link),
        ):
            self.assertEqual(self.client.get(url).status_code, 404)


class SharedGraveTests(GraveTestCase):
    def setUp(self) -> None:
        self.shared = self.grave(place=self.place)
        self.own_link = self.link(self.shared)
        self.other_link = self.link(self.shared, person=self.other_person)
        self.edit_url = self.link_url("site-edit", self.own_link)

    def test_edit_changes_grave_for_everyone_with_warning(self) -> None:
        self.client.force_login(self.editor)
        self.assertContains(
            self.client.get(self.edit_url), "platí pro všechny osoby"
        )
        self.assertRedirects(
            self.client.post(self.edit_url, self.site_data()), self.card
        )
        self.shared.refresh_from_db()
        self.assertEqual(self.shared.cemetery_name, "Lesní hřbitov")
        self.assertEqual(self.shared.created_by, self.editor)
        self.assertContains(
            self.client.get(self.url("grave-sites", self.other_person.pk)),
            "Lesní hřbitov",
        )

    def assert_refused(self) -> None:
        for method, headers in (
            (self.client.get, {}),
            (self.client.post, {}),
            (self.client.post, HTMX),
        ):
            response = method(self.edit_url, self.site_data(), headers=headers)
            self.assertContains(response, SHARED_REFUSAL)
            # Pod panelem je karta s hrobem osoby; odmítnutí nic nepřidá.
            panel = response.content.decode().split('id="person-panel"')[-1]
            self.assertIn(SHARED_REFUSAL, panel)
            self.assertNotIn("Městský hřbitov", panel)
            if headers:
                self.assertNotContains(response, "Karel")
        self.shared.refresh_from_db()
        self.assertEqual(self.shared.cemetery_name, "Městský hřbitov")

    def test_hidden_or_archived_person_blocks_edit(self) -> None:
        self.client.force_login(self.editor)
        for changes in (
            {"access_level": AccessLevel.RESTRICTED},
            {"archived_at": timezone.now()},
        ):
            with self.subTest(changes=changes):
                people = Person.objects.filter(pk=self.other_person.pk)
                people.update(**changes)
                self.assert_refused()
                self.client.force_login(self.administrator)
                self.assertContains(
                    self.client.get(self.edit_url), "Upravit hrobové místo"
                )
                self.assertNotContains(
                    self.client.get(self.edit_url), SHARED_REFUSAL
                )
                self.client.force_login(self.editor)
                people.update(
                    access_level=AccessLevel.PUBLIC, archived_at=None
                )

    def test_archived_link_counts_but_deleted_does_not(self) -> None:
        self.client.force_login(self.editor)
        Person.objects.filter(pk=self.other_person.pk).update(
            access_level=AccessLevel.RESTRICTED
        )
        links = PersonGraveSite.objects.filter(pk=self.other_link.pk)
        links.update(archived_at=timezone.now())
        self.assert_refused()
        links.update(deleted_at=timezone.now())
        self.assertRedirects(
            self.client.post(self.edit_url, self.site_data()), self.card
        )

    def test_hidden_place_is_not_lost(self) -> None:
        GraveSite.objects.filter(pk=self.shared.pk).update(
            place=self.hidden_place
        )
        self.client.force_login(self.editor)
        self.assertNotContains(self.client.get(self.card), self.edit_url)
        for method in (self.client.get, self.client.post):
            self.assertEqual(
                method(self.edit_url, self.site_data()).status_code, 404
            )
        self.shared.refresh_from_db()
        self.assertEqual(self.shared.place, self.hidden_place)


class GraveArchiveTests(GraveTestCase):
    def test_archive_and_restore_keep_grave(self) -> None:
        link = self.link()
        self.client.force_login(self.editor)
        archive = self.url("grave-link-archive-list", self.person.pk)
        self.assertRedirects(
            self.client.post(self.link_url("archive", link), {"reason": "Omyl"}),
            self.card,
        )
        link.refresh_from_db()
        self.assertEqual(link.archived_by, self.editor)
        self.assertIsNone(link.grave_site.archived_at)
        card = self.client.get(self.card)
        self.assertNotContains(card, "Městský hřbitov")
        self.assertContains(card, "Archiv (1)")
        for url in (archive, self.url("archive", self.person.pk)):
            response = self.client.get(url)
            self.assertContains(response, "Městský hřbitov")
            self.assertContains(response, "Důvod archivace: Omyl")
        response = self.client.post(
            self.link_url("restore", link), headers=HTMX
        )
        self.assertEqual(response["HX-Push-Url"], archive)
        link.refresh_from_db()
        self.assertIsNone(link.archived_at)

    def test_restore_refuses_active_duplicate(self) -> None:
        grave = self.grave()
        archived = self.link(grave, archived_at=timezone.now())
        self.link(grave)
        self.client.force_login(self.editor)
        self.assertContains(
            self.client.post(self.link_url("restore", archived)),
            "aktivní vazbu se stejnou",
        )
        with self.assertRaises(ValidationError):
            restore_person_grave_link(
                person=self.person, record=archived, actor=self.editor
            )
        archived.refresh_from_db()
        self.assertIsNotNone(archived.archived_at)

    def test_archive_is_closed_without_permission(self) -> None:
        link = self.link(archived_at=timezone.now())
        for actor in (None, self.reader):
            self.client.logout()
            if actor:
                self.client.force_login(actor)
            self.assertEqual(
                self.client.get(
                    self.url("grave-link-archive-list", self.person.pk)
                ).status_code,
                404,
            )
            self.assertEqual(
                self.client.post(self.link_url("restore", link)).status_code,
                404,
            )

    def test_archive_does_not_reveal_hidden_place(self) -> None:
        self.link(
            self.grave(cemetery_name="", location_text="", latitude=50,
                       longitude=14, place=self.hidden_place),
            archived_at=timezone.now(),
        )
        self.client.force_login(self.editor)
        response = self.client.get(
            self.url("grave-link-archive-list", self.person.pk)
        )
        self.assertContains(response, "Hrobové nebo pamětní místo")
        self.assertNotContains(response, "Tajná osada")

    def test_pdf_excludes_archived_and_deleted(self) -> None:
        now = timezone.now()
        self.link(self.grave(cemetery_name="Aktivní"))
        self.link(self.grave(cemetery_name="Archivní"), archived_at=now)
        self.link(self.grave(cemetery_name="Smazaný"), deleted_at=now)
        export = str(
            get_person_pdf_export(
                person_id=self.person.pk, actor=self.administrator
            )
        )
        self.assertIn("Aktivní", export)
        self.assertNotIn("Archivní", export)
        self.assertNotIn("Smazaný", export)

    @override_settings(DEBUG=True)
    def test_query_count_does_not_grow(self) -> None:
        self.client.force_login(self.editor)
        urls = (
            self.card,
            self.picker_url,
            self.url("grave-link-archive-list", self.person.pk),
        )

        def fill() -> None:
            self.link(self.grave(place=self.place))
            self.link(
                self.grave(place=self.place), archived_at=timezone.now()
            )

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
