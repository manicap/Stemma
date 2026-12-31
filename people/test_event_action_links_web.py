"""Akce události se nenabízejí, když je server odmítne kvůli účastníkovi."""

from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from .family_test_base import FamilyTestCase
from .models import Person

ACTIONS = ("/upravit/", "/archivovat/", "/smazat/", "/ucastnici/")


class EventActionLinksWebTests(FamilyTestCase):
    def pages(self, event) -> tuple[str, str]:
        return (
            self.card("events", self.anna),
            self.client.get(
                self.url("event-detail", self.anna, event)
            ).content.decode(),
        )

    def assert_actions(self, event, *, offered: bool) -> None:
        card, detail = self.pages(event)
        self.assertIn(self.url("event-detail", self.anna, event), card)
        links = (
            self.url("marriage-edit", self.anna, event),
            self.url("event-archive", self.anna, event),
            self.url("event-trash", self.anna, event),
        )
        for page in (card, detail):
            for link in links:
                self.assertEqual(link in page, offered, link)
        self.assertEqual(
            self.url("event-participant-add", self.anna, event) in detail,
            offered,
        )
        if not offered:
            for page in (card, detail):
                self.assertNotIn(f"/udalosti/{event.pk}/ucastnici/", page)
            for link in links:
                self.assertEqual(self.client.get(link).status_code, 404)

    def witnessed(self, witness):
        return self.event(
            "marriage",
            (self.anna, "spouse"),
            (self.jan, "spouse"),
            (witness, "witness"),
        )

    def test_all_participants_available_offers_actions(self) -> None:
        self.assert_actions(self.witnessed(self.petr), offered=True)

    def test_hidden_spouse(self) -> None:
        self.assert_actions(self.marriage(second=self.hidden), offered=False)

    def test_hidden_witness(self) -> None:
        self.assert_actions(self.witnessed(self.hidden), offered=False)

    def test_archived_and_deleted_participant(self) -> None:
        for field in ("archived_at", "deleted_at"):
            with self.subTest(field=field):
                witness = self.person(field)
                event = self.witnessed(witness)
                Person.objects.filter(pk=witness.pk).update(
                    **{field: timezone.now()}
                )
                self.assert_actions(event, offered=False)

    def test_card_queries_do_not_grow_with_events(self) -> None:
        def count() -> int:
            with CaptureQueriesContext(connection) as queries:
                self.card("events", self.anna)
            return len(queries)

        self.witnessed(self.petr)
        count()
        before = count()
        for _index in range(4):
            self.witnessed(self.petr)
            self.witnessed(self.hidden)
        self.assertEqual(count(), before)
