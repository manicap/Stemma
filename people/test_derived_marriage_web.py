"""Manželství odvozené ze sňatku na kartě Vztahy a v PDF."""

from django.contrib.auth.models import AnonymousUser
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from common.choices import AccessLevel, DateQualifier, Gender

from .family_test_base import FamilyTestCase
from .models import Person
from .selectors import get_visible_relationship_overview


class DerivedMarriageWebTests(FamilyTestCase):
    def labels(self, person, actor=None) -> dict[int, list[str]]:
        return {
            item.person.pk: [reason.label for reason in item.reasons]
            for item in get_visible_relationship_overview(
                person=person, actor=actor or self.editor
            )
        }

    def test_both_cards_show_spouse_with_link_and_year(self) -> None:
        event = self.marriage(year=1950)
        for person, other, label in (
            (self.anna, self.jan, "manžel"),
            (self.jan, self.anna, "manželka"),
        ):
            card = self.card("relationships", person)
            self.assertIn(f'<p class="family-label">{label}</p>', card)
            self.assertIn("Sňatek 1950", card)
            self.assertIn(self.url("event-detail", person, event), card)
            self.assertNotIn("Upravit vztah", card)
            self.assertEqual(self.labels(person), {other.pk: [label]})
        items = self.pdf(self.anna, self.editor).relationships
        self.assertEqual(
            [(item.title, item.lines) for item in items],
            [("Jan Novák", ("manžel (sňatek 1950)",))],
        )

    def test_unknown_date_and_gender(self) -> None:
        self.marriage(second=self.person("Alex"))
        self.assertIn(
            '<p class="family-label">manžel nebo manželka</p>',
            self.card("relationships", self.anna),
        )
        self.assertEqual(
            self.pdf(self.anna, self.editor).relationships[0].lines,
            ("manžel nebo manželka",),
        )

    def test_more_marriages_of_a_couple_are_one_item(self) -> None:
        first = self.marriage(year=1950)
        second = self.marriage(
            year=1951, date_qualifier=DateQualifier.APPROXIMATE
        )
        card = self.card("relationships", self.anna)
        self.assertEqual(card.count('<p class="family-label">manžel</p>'), 1)
        for event in (first, second):
            self.assertIn(self.url("event-detail", self.anna, event), card)
        self.assertIn("Sňatek asi 1951", card)
        self.assertEqual(
            self.pdf(self.anna, self.editor).relationships[0].lines,
            ("manžel (sňatek 1950, sňatek asi 1951)",),
        )

    def test_former_marriage_rules(self) -> None:
        former = {self.jan.pk: ["bývalý manžel"]}
        current = {self.jan.pk: ["manžel"]}
        unknown = self.marriage()
        self.assertEqual(self.labels(self.anna), current)
        self.divorce(year=1960)
        self.assertEqual(self.labels(self.anna), former)
        same_year = self.marriage(year=1960)
        self.assertEqual(self.labels(self.anna), former)
        uncertain = self.marriage(
            year=1970, date_qualifier=DateQualifier.AFTER
        )
        self.assertEqual(self.labels(self.anna), former)
        self.marriage(year=1965)
        self.assertEqual(self.labels(self.anna), current)
        self.divorce(year=1980)
        self.assertEqual(self.labels(self.anna), former)
        self.assertEqual(
            self.labels(self.jan), {self.anna.pk: ["bývalá manželka"]}
        )
        for event in (unknown, same_year, uncertain):
            self.assertIn(
                self.url("event-detail", self.anna, event),
                self.card("relationships", self.anna),
            )

    def test_divorce_with_unknown_date_wins(self) -> None:
        self.marriage(year=1970)
        self.divorce()
        self.assertEqual(
            self.labels(self.anna), {self.jan.pk: ["bývalý manžel"]}
        )

    def test_death_does_not_change_label(self) -> None:
        self.marriage(year=1950)
        self.event("death", (self.jan, "deceased_person"), year=1960)
        self.assertEqual(self.labels(self.anna), {self.jan.pk: ["manžel"]})

    def test_hidden_archived_and_deleted_inputs_are_ignored(self) -> None:
        self.marriage(second=self.hidden)
        self.marriage(access_level=AccessLevel.ADMIN_ONLY)
        self.marriage(archived_at=timezone.now())
        self.marriage(deleted_at=timezone.now())
        deleted = self.person("Smazaný")
        archived = self.person("Archivní")
        self.marriage(second=deleted)
        self.marriage(second=archived)
        Person.objects.filter(pk=deleted.pk).update(deleted_at=timezone.now())
        Person.objects.filter(pk=archived.pk).update(archived_at=timezone.now())
        for actor, client in (
            (self.editor, self.client),
            (AnonymousUser(), self.client_for()),
        ):
            self.assertEqual(self.labels(self.anna, actor), {})
            self.assertEqual(self.pdf(self.anna, actor).relationships, ())
            card = self.card("relationships", self.anna, client)
            # Prázdné políčko není údaj, vypadá stejně u každého bez partnera.
            card = card.replace("+ Přidat manžela nebo manželku", "")
            self.assertNotIn("manžel", card)
            self.assertNotIn("Skrytec", card)

    def test_hidden_divorce_is_not_hinted(self) -> None:
        self.marriage(year=1950)
        self.divorce(year=1960, access_level=AccessLevel.ADMIN_ONLY)
        self.divorce(year=1961, archived_at=timezone.now())
        self.assertEqual(self.labels(self.anna), {self.jan.pk: ["manžel"]})
        root = self.user(None, "root", is_superuser=True)
        self.assertEqual(
            self.labels(self.anna, root), {self.jan.pk: ["bývalý manžel"]}
        )

    def test_divorce_alone_does_not_create_spouse(self) -> None:
        self.divorce(year=1960)
        self.assertEqual(self.labels(self.anna), {})

    def test_stored_spouse_link_merges_with_marriage(self) -> None:
        link = self.relationship("spouse", self.anna, self.jan)
        self.relationship("partner", self.anna, self.jan)
        self.assertEqual(
            self.labels(self.anna), {self.jan.pk: ["manžel", "partner"]}
        )
        self.marriage(year=1950)
        items = get_visible_relationship_overview(
            person=self.anna, actor=self.editor
        )
        self.assertEqual(len(items), 1)
        reason = items[0].reasons[0]
        self.assertEqual(reason.relationship_ids, (link.pk,))
        self.assertEqual(len(reason.events), 1)
        self.assertEqual(
            self.labels(self.anna), {self.jan.pk: ["manžel", "partner"]}
        )
        self.divorce(year=1960)
        self.assertEqual(
            self.labels(self.anna),
            {self.jan.pk: ["bývalý manžel", "partner"]},
        )

    def test_archiving_on_one_card_removes_spouse_on_the_other(self) -> None:
        event = self.marriage()
        self.client.post(self.url("event-archive", self.anna, event))
        self.assertEqual(self.labels(self.jan), {})
        self.client.post(self.url("event-restore", self.anna, event))
        self.assertEqual(self.labels(self.jan), {self.anna.pk: ["manželka"]})

    def test_spouse_type_is_not_offered_for_writing(self) -> None:
        card = self.card("relationships", self.anna)
        self.assertNotIn("vztahy/manzel", card)
        self.assertEqual(
            self.client.get(
                f"/osoby/{self.anna.pk}/vztahy/manzel/pridat/"
            ).status_code,
            404,
        )

    def test_people_are_sorted_and_queries_stay_constant(self) -> None:
        self.marriage(second=self.person("Zora", "Žák", gender=Gender.FEMALE))

        def count() -> int:
            with CaptureQueriesContext(connection) as queries:
                self.labels(self.anna)
            return len(queries)

        before = count()
        for index in range(4):
            spouse = self.person(f"Další{index}", "Adam")
            self.marriage(second=spouse)
            self.divorce(second=spouse)
        self.assertEqual(count(), before)
        items = get_visible_relationship_overview(
            person=self.anna, actor=self.editor
        )
        self.assertEqual(items[-1].person.first_name, "Zora")
