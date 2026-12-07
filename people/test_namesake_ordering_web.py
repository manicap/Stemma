"""Řazení jmenovců podle neaktivních narození (doplněk A k ACP-007)."""

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from common.choices import AccessLevel, DatePrecision, DateQualifier
from events.models import Event, EventParticipant, EventType, ParticipantRole
from events.services import archive_event, purge_event, trash_event

from .derived_selectors import get_visible_person_presentations
from .models import Person
from .pdf_exports import get_person_pdf_export


class NamesakeInactiveBirthOrderingTests(TestCase):
    def setUp(self) -> None:
        self.editor_a = self.user("Editor", "order-a")
        self.editor_b = self.user("Editor", "order-b")
        self.reader = self.user("Čtenář", "order-reader")
        self.admin = self.user(None, "order-admin", is_superuser=True)
        self.older = self.person()
        self.younger = self.person()
        self.older_birth = self.birth(self.older, 1900)
        self.birth(self.younger, 1950)

    @staticmethod
    def user(group, username, **values):
        actor = get_user_model().objects.create_user(
            username=username, **values
        )
        if group:
            actor.groups.add(Group.objects.get(name=group))
        return actor

    @staticmethod
    def person(first="Josef", last="Dvořák") -> Person:
        return Person.objects.create(
            first_name=first,
            last_name=last,
            access_level=AccessLevel.PUBLIC,
        )

    def birth(self, person, year) -> Event:
        event = Event.objects.create(
            event_type=EventType.objects.get(code="birth"),
            date_precision=DatePrecision.YEAR,
            date_qualifier=DateQualifier.NONE,
            start_year=year,
            sort_date=f"{year}-01-01",
            sort_date_end=f"{year}-12-31",
            access_level=AccessLevel.PUBLIC,
            created_by=self.editor_a,
        )
        EventParticipant.objects.create(
            event=event,
            person=person,
            role=ParticipantRole.objects.get(code="born_person"),
        )
        return event

    def facts(self, actor, person=None):
        return {
            item.person.pk: item.facts
            for item in get_visible_person_presentations(actor=actor)
        }[(person or self.older).pk]

    def suffix(self, actor, person=None) -> str:
        return self.facts(actor, person).roman_suffix

    def page(self, actor, url_name, *args) -> str:
        self.client.force_login(actor)
        response = self.client.get(reverse(url_name, args=args))
        self.assertEqual(response.status_code, 200)
        return response.content.decode()

    def test_owner_of_trash_keeps_number_on_card_trash_and_purge(self) -> None:
        trash_event(event=self.older_birth, deleted_by=self.editor_a)

        self.assertEqual(self.suffix(self.editor_a), "I.")
        card = self.page(self.editor_a, "people:detail", self.older.pk)
        self.assertIn("<h2>Josef Dvořák I.</h2>", card)
        label = "Josef Dvořák I. (bez data narození)"
        self.assertIn(label, self.page(self.editor_a, "trash:list"))
        self.assertIn(
            label,
            self.page(
                self.editor_a,
                "trash:purge",
                "udalost",
                self.older_birth.pk,
            ),
        )

    def test_foreign_trash_does_not_influence_other_editor(self) -> None:
        trash_event(event=self.older_birth, deleted_by=self.editor_a)
        before = (
            self.suffix(self.editor_b),
            self.suffix(self.editor_b, self.younger),
        )
        self.assertEqual(before, ("II.", "I."))

        purge_event(event=self.older_birth)

        self.assertEqual(
            (
                self.suffix(self.editor_b),
                self.suffix(self.editor_b, self.younger),
            ),
            before,
        )

    def test_trash_admin_sees_stable_number(self) -> None:
        trash_event(event=self.older_birth, deleted_by=self.editor_a)

        self.assertEqual(self.suffix(self.admin), "I.")

    def test_archived_birth_orders_only_for_archive_viewers(self) -> None:
        archive_event(event=self.older_birth, archived_by=self.editor_a)

        self.assertEqual(self.suffix(self.editor_a), "I.")
        self.assertEqual(self.suffix(self.editor_b), "I.")
        self.assertEqual(self.suffix(self.reader), "II.")

    def test_active_birth_wins_over_archived_one(self) -> None:
        archive_event(event=self.older_birth, archived_by=self.editor_a)
        self.birth(self.older, 1990)

        facts = self.facts(self.editor_a)

        self.assertEqual(facts.roman_suffix, "II.")
        self.assertEqual(facts.birth_text, "1990")

    def test_two_inactive_births_count_as_unknown(self) -> None:
        archive_event(event=self.older_birth, archived_by=self.editor_a)
        second = self.birth(self.older, 1901)
        trash_event(event=second, deleted_by=self.editor_a)

        self.assertEqual(self.suffix(self.editor_a), "II.")

    def test_year_from_inactive_birth_is_never_shown(self) -> None:
        for deactivate in (
            lambda: archive_event(
                event=self.older_birth, archived_by=self.editor_a
            ),
            lambda: trash_event(
                event=self.older_birth, deleted_by=self.editor_a
            ),
        ):
            deactivate()
            facts = self.facts(self.editor_a)
            self.assertEqual(facts.roman_suffix, "I.")
            self.assertIsNone(facts.birth_text)
            self.assertIsNone(facts.birth_sort_date)
            self.assertIsNone(facts.age)
            self.assertFalse(facts.is_deceased)
            card = self.page(self.editor_a, "people:detail", self.older.pk)
            self.assertNotIn("1900", card)
            export = get_person_pdf_export(
                person_id=self.older.pk, actor=self.editor_a
            )
            self.assertIn("Josef Dvořák I.", export.display_name)
            self.assertNotIn("1900", repr(export))

    def test_purged_birth_no_longer_orders(self) -> None:
        trash_event(event=self.older_birth, deleted_by=self.editor_a)
        purge_event(event=self.older_birth)

        self.assertEqual(self.suffix(self.editor_a), "II.")

    def test_query_count_does_not_grow_with_namesakes(self) -> None:
        trash_event(event=self.older_birth, deleted_by=self.editor_a)

        def count() -> int:
            with CaptureQueriesContext(connection) as queries:
                get_visible_person_presentations(actor=self.editor_a)
            return len(queries)

        baseline = count()
        for index in range(5):
            person = self.person()
            event = self.birth(person, 1910 + index)
            archive_event(event=event, archived_by=self.editor_a)

        self.assertEqual(count(), baseline)
