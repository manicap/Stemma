from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from common.choices import AccessLevel, DatePrecision, DateQualifier
from events.life_events import get_life_event_kind
from events.models import Event, EventParticipant, EventType, ParticipantRole
from events.services import archive_event

from .models import Person, Relationship, RelationshipType
from .services import archive_relationship


class PersonArchiveWebTests(TestCase):
    def setUp(self) -> None:
        self.person = self.make_person("Anna")
        self.editor = self.user("sum-editor", group="Editor")
        self.client.force_login(self.editor)

    @staticmethod
    def make_person(first, access_level=AccessLevel.PUBLIC) -> Person:
        return Person.objects.create(
            first_name=first,
            last_name="Nováková",
            access_level=access_level,
        )

    @staticmethod
    def user(username, group=None, permissions=()):
        actor = get_user_model().objects.create_user(username=username)
        if group:
            actor.groups.add(Group.objects.get(name=group))
        for label in permissions:
            app_label, codename = label.split(".")
            actor.user_permissions.add(
                Permission.objects.get(
                    content_type__app_label=app_label, codename=codename
                )
            )
        return actor

    def make_event(self, title) -> Event:
        event = Event.objects.create(
            event_type=EventType.objects.get(code="employment"),
            title=title,
            date_precision=DatePrecision.YEAR,
            date_qualifier=DateQualifier.NONE,
            start_year=1950,
            created_by=self.editor,
        )
        EventParticipant.objects.create(
            event=event,
            person=self.person,
            role=ParticipantRole.objects.get(
                code=get_life_event_kind("employment").role_code
            ),
        )
        archive_event(event=event, archived_by=self.editor)
        return event

    def make_relationship(
        self, first, access_level=AccessLevel.PUBLIC
    ) -> Relationship:
        relationship = Relationship.objects.create(
            relationship_type=RelationshipType.objects.get(code="partner"),
            person_a=self.person,
            person_b=self.make_person(first, access_level),
            date_precision=DatePrecision.UNKNOWN,
            date_qualifier=DateQualifier.NONE,
            access_level=AccessLevel.PUBLIC,
            created_by=self.editor,
        )
        archive_relationship(
            relationship=relationship, archived_by=self.editor
        )
        return relationship

    def url(self, name="archive", *extra) -> str:
        return reverse(f"people:{name}", args=(self.person.pk, *extra))

    def test_editor_sees_both_sections_newest_first(self) -> None:
        self.make_event("Starší práce")
        self.make_event("Novější práce")
        self.make_relationship("Bedřich")

        response = self.client.get(self.url())

        self.assertContains(response, "Archivované události (2)")
        self.assertContains(response, "Archivované vztahy (1)")
        self.assertContains(response, "Bedřich Nováková")
        content = response.content.decode()
        self.assertLess(
            content.index("Novější práce"), content.index("Starší práce")
        )

    def test_empty_sections(self) -> None:
        response = self.client.get(self.url())

        self.assertContains(response, "Žádné archivované události")
        self.assertContains(response, "Žádné archivované vztahy")

    def test_single_permission_shows_single_section_and_count(self) -> None:
        self.make_event("Práce")
        self.make_relationship("Bedřich")
        cases = (
            ("events.change_event", "události", "vztahy"),
            ("people.change_relationship", "vztahy", "události"),
        )
        for permission, shown, hidden in cases:
            with self.subTest(permission=permission):
                self.client.force_login(
                    self.user(
                        permission.replace(".", "-"),
                        permissions=(permission,),
                    )
                )
                response = self.client.get(self.url())
                self.assertContains(response, f"Archivované {shown} (1)")
                self.assertNotContains(response, f"Archivované {hidden}")
                self.assertContains(
                    self.client.get(self.url("detail")), "Archiv (1)"
                )

    def test_reader_and_anonymous_get_404_and_no_link(self) -> None:
        self.make_event("Práce")
        for actor in (self.user("sum-reader", group="Čtenář"), None):
            with self.subTest(actor=actor):
                self.client.logout()
                if actor:
                    self.client.force_login(actor)
                self.assertEqual(
                    self.client.get(self.url()).status_code, 404
                )
                self.assertNotContains(
                    self.client.get(self.url("detail")), self.url()
                )

    def test_hidden_counterpart_is_not_listed_or_counted(self) -> None:
        self.make_relationship("Tajný", access_level=AccessLevel.ADMIN_ONLY)

        for name in ("archive", "relationship-archive-list"):
            self.assertNotContains(
                self.client.get(self.url(name)), "Tajný"
            )
        self.assertContains(
            self.client.get(self.url("detail")), "Archiv (0)"
        )

    def test_card_count_and_links_from_partial_archives(self) -> None:
        self.make_event("Práce")
        self.make_relationship("Bedřich")

        self.assertContains(
            self.client.get(self.url("detail")), "Archiv (2)"
        )
        for name in ("event-archive-list", "relationship-archive-list"):
            response = self.client.get(self.url(name))
            self.assertContains(response, "Celý archiv osoby")
            self.assertNotContains(response, "next=")

    def test_actions_return_to_summary(self) -> None:
        cases = (
            ("event-restore", self.make_event),
            ("event-trash", self.make_event),
            ("relationship-restore", self.make_relationship),
            ("relationship-trash", self.make_relationship),
        )
        for index, (name, factory) in enumerate(cases):
            for htmx in (False, True):
                with self.subTest(action=name, htmx=htmx):
                    item = factory(f"Položka{index}{int(htmx)}")
                    action = self.url(name, item.pk)
                    summary = self.client.get(self.url())
                    self.assertContains(summary, f"{action}?next=")

                    confirm = self.client.get(action, {"next": self.url()})
                    self.assertContains(
                        confirm,
                        f'name="next" value="{self.url()}"',
                    )
                    headers = {"HX-Request": "true"} if htmx else {}
                    response = self.client.post(
                        action, {"next": self.url()}, headers=headers
                    )
                    if htmx:
                        self.assertEqual(response.status_code, 200)
                        self.assertEqual(
                            response["HX-Push-Url"], self.url()
                        )
                        self.assertContains(response, "person-archive-heading")
                    else:
                        self.assertRedirects(response, self.url())

    def test_actions_without_or_with_foreign_next_keep_default(self) -> None:
        for target in ("", "https://example.com/", "//example.com", "/kos/"):
            with self.subTest(target=target):
                event = self.make_event("Práce")
                response = self.client.post(
                    self.url("event-restore", event.pk), {"next": target}
                )
                self.assertRedirects(
                    response,
                    self.url("event-archive-list"),
                    fetch_redirect_response=False,
                )

    def test_query_count_does_not_grow_with_items(self) -> None:
        def count(name) -> int:
            with CaptureQueriesContext(connection) as queries:
                self.assertEqual(
                    self.client.get(self.url(name)).status_code, 200
                )
            return len(queries)

        self.make_event("Práce 0")
        self.make_relationship("Osoba0")
        before = {name: count(name) for name in ("archive", "detail")}
        for index in range(1, 6):
            self.make_event(f"Práce {index}")
            self.make_relationship(f"Osoba{index}")

        self.assertEqual(
            {name: count(name) for name in before}, before
        )
