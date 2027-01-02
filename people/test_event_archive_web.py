from io import BytesIO

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.exceptions import PermissionDenied, ValidationError
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from pypdf import PdfReader

from common.choices import AccessLevel, DatePrecision, DateQualifier
from events.life_events import LIFE_EVENT_KINDS, get_life_event_kind
from events.models import Event, EventParticipant, EventType, ParticipantRole
from events.services import archive_event, restore_archived_event
from events.use_cases import (
    archive_person_life_event,
    restore_person_life_event,
)
from places.models import Place

from .models import Person
from .pdf_exports import build_person_pdf, get_person_pdf_export

ONCE = ("birth", "death", "baptism", "funeral")
REPEATABLE = ("education", "graduation", "military_service", "employment")


def uname(code: str) -> str:
    return code.replace("_", "-")


class EventArchiveWebTests(TestCase):
    def setUp(self) -> None:
        self.person = Person.objects.create(
            first_name="Anna",
            last_name="Nováková",
            access_level=AccessLevel.PUBLIC,
        )
        self.editor = self.user("Editor", "arch-editor")
        self.client.force_login(self.editor)

    @staticmethod
    def user(group: str | None, username: str):
        actor = get_user_model().objects.create_user(username=username)
        if group:
            actor.groups.add(Group.objects.get(name=group))
        return actor

    def make_event(
        self, code: str, person=None, title="Událost", **values: object
    ) -> Event:
        kind = get_life_event_kind(code)
        event = Event.objects.create(
            event_type=EventType.objects.get(code=code),
            title=title,
            date_precision=DatePrecision.YEAR,
            date_qualifier=DateQualifier.NONE,
            start_year=1950,
            **values,
        )
        EventParticipant.objects.create(
            event=event,
            person=person or self.person,
            role=ParticipantRole.objects.get(code=kind.role_code),
        )
        return event

    def archive_url(self, event: Event, person=None) -> str:
        return reverse(
            "people:event-archive",
            args=((person or self.person).pk, event.pk),
        )

    def restore_url(self, event: Event, person=None) -> str:
        return reverse(
            "people:event-restore",
            args=((person or self.person).pk, event.pk),
        )

    @property
    def list_url(self) -> str:
        return reverse("people:event-archive-list", args=(self.person.pk,))

    @property
    def card_url(self) -> str:
        return reverse("people:events", args=(self.person.pk,))

    # --- services / use-cases / HTTP for every type -----------------

    def test_archive_and_restore_every_type_via_service_use_case_http(
        self,
    ) -> None:
        for kind in LIFE_EVENT_KINDS:
            code = kind.code
            with self.subTest(code=code):
                person = Person.objects.create(
                    first_name=f"P{code}", last_name="Test"
                )
                # service
                svc = self.make_event(code, person=person, title="S")
                archived = archive_event(
                    event=svc, archived_by=self.editor, reason=" důvod "
                )
                self.assertIsNotNone(archived.archived_at)
                self.assertEqual(archived.archive_reason, "důvod")
                self.assertEqual(archived.archived_by, self.editor)
                with self.assertRaises(ValidationError):
                    archive_event(event=svc, archived_by=self.editor)
                restored = restore_archived_event(event=svc)
                self.assertIsNone(restored.archived_at)
                self.assertIsNone(restored.archived_by)
                self.assertEqual(restored.archive_reason, "")
                with self.assertRaises(ValidationError):
                    restore_archived_event(event=svc)
                # use-case
                uc = svc
                archive_person_life_event(
                    person=person, event=uc, actor=self.editor, reason="r"
                )
                uc.refresh_from_db()
                self.assertIsNotNone(uc.archived_at)
                restore_person_life_event(
                    person=person, event=uc, actor=self.editor
                )
                uc.refresh_from_db()
                self.assertIsNone(uc.archived_at)
                # HTTP
                url = reverse(
                    "people:event-archive", args=(person.pk, uc.pk)
                )
                self.assertEqual(self.client.get(url).status_code, 200)
                response = self.client.post(
                    url, {"reason": "Změna pohledu"}
                )
                self.assertEqual(response.status_code, 302)
                uc.refresh_from_db()
                self.assertEqual(uc.archive_reason, "Změna pohledu")
                restore = reverse(
                    "people:event-restore", args=(person.pk, uc.pk)
                )
                self.assertEqual(self.client.get(restore).status_code, 200)
                response = self.client.post(restore)
                self.assertEqual(response.status_code, 302)
                uc.refresh_from_db()
                self.assertIsNone(uc.archived_at)

    def test_htmx_archive_and_restore_responses(self) -> None:
        event = self.make_event("education", title="Škola")
        response = self.client.post(
            self.archive_url(event),
            {"reason": ""},
            HTTP_HX_REQUEST="true",
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Událost byla archivována.")
        self.assertContains(response, 'hx-swap-oob="outerHTML"')
        self.assertEqual(response.headers["HX-Push-Url"], self.card_url)
        response = self.client.post(
            self.restore_url(event), HTTP_HX_REQUEST="true"
        )
        self.assertContains(response, "Událost byla obnovena.")
        self.assertEqual(response.headers["HX-Push-Url"], self.list_url)

    # --- derived facts -------------------------------------------------

    def test_archiving_death_removes_and_restoring_returns_state(self) -> None:
        death = self.make_event("death", title="")
        detail = reverse("people:detail", args=(self.person.pk,))
        self.assertContains(self.client.get(detail), "Úmrtí:</span>")
        self.client.post(self.archive_url(death), {"reason": ""})
        response = self.client.get(detail)
        self.assertNotContains(response, "Úmrtí:</span>")
        self.assertContains(response, "Žijící osoba")
        self.client.post(self.restore_url(death))
        self.assertContains(self.client.get(detail), "Úmrtí:</span>")

    def test_archived_birth_not_in_derived_age(self) -> None:
        birth = self.make_event("birth", title="")
        detail = reverse("people:detail", args=(self.person.pk,))
        self.assertContains(self.client.get(detail), "1950")
        self.client.post(self.archive_url(birth), {"reason": ""})
        self.assertNotContains(self.client.get(detail), "1950")

    # --- duplicity rules -----------------------------------------------

    def test_once_per_person_new_event_after_archive_and_restore_guard(
        self,
    ) -> None:
        for code in ONCE:
            with self.subTest(code=code):
                person = Person.objects.create(first_name=f"D{code}")
                old = self.make_event(code, person=person, title="")
                archive_person_life_event(
                    person=person, event=old, actor=self.editor
                )
                create = reverse(
                    f"people:{uname(code)}-create", args=(person.pk,)
                )
                self.assertEqual(self.client.get(create).status_code, 200)
                new = self.make_event(code, person=person, title="")
                with self.assertRaises(ValidationError):
                    restore_archived_event(event=old)
                with self.assertRaises(ValidationError):
                    restore_person_life_event(
                        person=person, event=old, actor=self.editor
                    )
                response = self.client.post(
                    reverse(
                        "people:event-restore", args=(person.pk, old.pk)
                    )
                )
                self.assertEqual(response.status_code, 200)
                self.assertContains(response, "nelze obnovit")
                old.refresh_from_db()
                self.assertIsNotNone(old.archived_at)
                new.delete()
                restore_archived_event(event=old)

    def test_repeatable_types_have_no_restore_restriction(self) -> None:
        for code in REPEATABLE:
            with self.subTest(code=code):
                first = self.make_event(code, title="Jedna")
                archive_event(event=first, archived_by=self.editor)
                self.make_event(code, title="Dvě")
                restored = restore_archived_event(event=first)
                self.assertIsNone(restored.archived_at)

    # --- access control -------------------------------------------------

    def test_reader_anonymous_and_unprivileged_get_nothing(self) -> None:
        active = self.make_event("education", title="Aktivní")
        archived = self.make_event(
            "employment", title="Archivní", archived_at=timezone.now()
        )
        clients = []
        reader = self.client_class()
        reader.force_login(self.user("Čtenář", "arch-reader"))
        plain = self.client_class()
        plain.force_login(self.user(None, "arch-plain"))
        for client in (reader, plain, self.client_class()):
            self.assertEqual(client.get(self.list_url).status_code, 404)
            self.assertEqual(
                client.get(self.restore_url(archived)).status_code, 404
            )
            self.assertEqual(
                client.post(self.restore_url(archived)).status_code, 404
            )
            self.assertEqual(
                client.get(self.archive_url(active)).status_code, 403
            )
            self.assertEqual(
                client.post(self.archive_url(active), {}).status_code, 403
            )
            clients.append(client)
        active.refresh_from_db()
        archived.refresh_from_db()
        self.assertIsNone(active.archived_at)
        self.assertIsNotNone(archived.archived_at)
        for client in clients:
            card = client.get(self.card_url)
            self.assertNotContains(card, "Archivovat")
            self.assertNotContains(card, "Archiv (")
            self.assertNotContains(card, "Archivní")
        with self.assertRaises(PermissionDenied):
            archive_person_life_event(
                person=self.person,
                event=active,
                actor=get_user_model().objects.get(username="arch-reader"),
            )

    def test_hidden_foreign_wrong_and_unavailable_targets_fail_alike(
        self,
    ) -> None:
        hidden_person = Person.objects.create(
            first_name="Skrytá", access_level=AccessLevel.ADMIN_ONLY
        )
        other = Person.objects.create(first_name="Cizí")
        hidden_event = self.make_event(
            "education", access_level=AccessLevel.ADMIN_ONLY
        )
        foreign = self.make_event("education", person=other)
        archived = self.make_event("education", archived_at=timezone.now())
        deleted = self.make_event("education", deleted_at=timezone.now())
        active = self.make_event("education")
        place = Place.objects.create(
            name="Tajné",
            normalized_name="tajne",
            access_level=AccessLevel.ADMIN_ONLY,
        )
        with_secret_place = self.make_event("education", place=place)
        urls = [
            self.archive_url(hidden_event),
            self.archive_url(foreign),
            self.archive_url(archived),
            self.archive_url(deleted),
            self.archive_url(with_secret_place),
            reverse("people:event-archive", args=(self.person.pk, 99999)),
            reverse(
                "people:event-archive", args=(hidden_person.pk, active.pk)
            ),
            self.restore_url(active),
            self.restore_url(foreign),
            reverse("people:event-restore", args=(self.person.pk, 99999)),
            self.restore_url(deleted),
        ]
        for url in urls:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 404)
                self.assertEqual(
                    self.client.post(url, {}).status_code, 404
                )
        for event in (hidden_event, foreign, with_secret_place):
            event.refresh_from_db()
            self.assertIsNone(event.archived_at)

    # --- lists and URLs ---------------------------------------------------

    def test_archive_list_and_card_are_disjoint(self) -> None:
        active = self.make_event("education", title="Aktivní škola")
        archived = self.make_event(
            "employment",
            title="Archivní práce",
            archived_at=timezone.now(),
            archive_reason="Už neplatí",
            archived_by=self.user("Editor", "tajny-archivar"),
        )
        card = self.client.get(self.card_url)
        archive = self.client.get(self.list_url)
        self.assertContains(card, "Aktivní škola")
        self.assertNotContains(card, "Archivní práce")
        self.assertContains(card, "Archiv (1)")
        self.assertContains(archive, "Archivní práce")
        self.assertContains(archive, "Důvod archivace: Už neplatí")
        self.assertContains(archive, "Archivováno")
        self.assertNotContains(archive, "Aktivní škola")
        self.assertNotContains(archive, "tajny-archivar")
        self.assertNotContains(
            archive,
            reverse(
                "people:employment-edit", args=(self.person.pk, archived.pk)
            ),
        )
        self.assertContains(archive, self.restore_url(archived))
        self.assertContains(card, self.archive_url(active))

    def test_archived_event_has_no_detail_or_edit(self) -> None:
        event = self.make_event("education", title="Škola")
        self.client.post(self.archive_url(event), {"reason": ""})
        detail = reverse(
            "people:event-detail", args=(self.person.pk, event.pk)
        )
        edit = reverse(
            "people:education-edit", args=(self.person.pk, event.pk)
        )
        self.assertEqual(self.client.get(detail).status_code, 404)
        self.assertEqual(self.client.get(edit).status_code, 404)
        self.assertEqual(self.client.post(edit, {}).status_code, 404)

    def test_detail_has_archive_button_for_manager_only(self) -> None:
        event = self.make_event("education", title="Škola")
        detail = reverse(
            "people:event-detail", args=(self.person.pk, event.pk)
        )
        self.assertContains(self.client.get(detail), self.archive_url(event))
        reader = self.client_class()
        reader.force_login(self.user("Čtenář", "arch-reader2"))
        self.assertNotContains(reader.get(detail), self.archive_url(event))

    def test_confirmation_warns_only_for_birth_and_death(self) -> None:
        warning = "přestanou odvozovat"
        for code in ("birth", "death"):
            event = self.make_event(code, title="")
            self.assertContains(
                self.client.get(self.archive_url(event)), warning
            )
        for code in ("baptism", "funeral", "education"):
            event = self.make_event(code, title="")
            self.assertNotContains(
                self.client.get(self.archive_url(event)), warning
            )

    def test_pdf_and_card_exclude_archived_events(self) -> None:
        event = self.make_event("education", title="Tajná škola")
        archive_person_life_event(
            person=self.person, event=event, actor=self.editor
        )
        self.assertNotContains(self.client.get(self.card_url), "Tajná škola")
        export = get_person_pdf_export(
            person_id=self.person.pk, actor=self.editor
        )
        text = "".join(
            page.extract_text()
            for page in PdfReader(BytesIO(build_person_pdf(export))).pages
        )
        self.assertNotIn("Tajná škola", text)

    def test_no_new_permission_or_migration_needed(self) -> None:
        self.assertTrue(self.editor.has_perm("events.change_event"))
