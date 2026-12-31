"""Sňatek a rozvod: zápis, popisky, archiv, Koš a neprozrazování."""

from unittest.mock import patch

from django.contrib.auth.models import AnonymousUser
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone

from common.choices import AccessLevel, DatePrecision, DateQualifier
from events.marriage_use_cases import (
    create_person_divorce,
    create_person_marriage,
)
from events.models import Event, EventParticipant, EventType
from events.selectors import get_visible_archived_life_events
from events.services import EventInput

from .family_test_base import HX, FamilyTestCase
from .models import Person

EVENT_FIELDS = (
    "date_precision",
    "date_qualifier",
    "start_year",
    "start_month",
    "start_day",
    "original_date_text",
    "date_note",
    "place",
    "location_detail",
    "title",
    "description",
    "access_level",
    "verification_status",
)


class MarriageEventsWebTests(FamilyTestCase):
    def post_marriage(self, spouse=None, client=None, **data):
        return (client or self.client).post(
            self.url("marriage-create", self.anna),
            self.event_data(counterpart=(spouse or self.jan).pk, **data),
        )

    def post_divorce(self, spouse=None, client=None, **data):
        return (client or self.client).post(
            self.url("divorce-create", self.anna),
            self.event_data(counterpart=(spouse or self.jan).pk, **data),
        )

    # --- zápis -------------------------------------------------------------

    def test_forms_render_every_field(self) -> None:
        event = self.marriage()
        self.assert_fields(
            self.url("marriage-create", self.anna), "counterpart", *EVENT_FIELDS
        )
        self.assert_fields(
            self.url("divorce-create", self.anna), "counterpart", *EVENT_FIELDS
        )
        self.assert_fields(
            self.url("marriage-edit", self.anna, event), *EVENT_FIELDS
        )
        page = self.client.get(self.url("marriage-create", self.anna))
        self.assertContains(page, "data-relationship-person-search")
        self.assertNotContains(page, 'name="confirm_duplicate"')
        self.assertNotContains(page, 'name="end_year"')

    def test_marriage_is_saved_with_both_spouses_and_unknown_date(self) -> None:
        response = self.post_marriage()
        self.assertRedirects(response, self.url("events", self.anna))
        event = Event.objects.get()
        self.assertEqual(event.event_type.code, "marriage")
        self.assertEqual(event.created_by, self.editor)
        self.assertEqual(event.date_precision, DatePrecision.UNKNOWN)
        self.assertEqual(
            set(event.participants.values_list("person_id", "role__code")),
            {(self.anna.pk, "spouse"), (self.jan.pk, "spouse")},
        )
        self.assertIn("Sňatek · Jan Novák", self.card("events", self.anna))
        self.assertIn("Sňatek · Anna Nováková", self.card("events", self.jan))

    def test_htmx_create_returns_card(self) -> None:
        response = self.client.post(
            self.url("marriage-create", self.anna),
            self.event_data(counterpart=self.jan.pk),
            **HX,
        )
        self.assertContains(response, "Sňatek byl uložen u obou manželů.")
        self.assertEqual(
            response.headers["HX-Push-Url"], self.url("events", self.anna)
        )

    def test_second_ceremony_needs_confirmation(self) -> None:
        self.post_marriage()
        response = self.post_marriage()
        self.assertContains(response, "Přesto vytvořit")
        self.assertContains(response, 'name="confirm_duplicate"')
        self.assertEqual(Event.objects.count(), 1)
        with self.assertRaises(ValidationError):
            create_person_marriage(
                person=self.jan,
                spouse=self.anna,
                data=self.input("marriage"),
                actor=self.editor,
            )
        self.assertEqual(
            self.post_marriage(confirm_duplicate="on").status_code, 302
        )
        self.assertEqual(Event.objects.count(), 2)

    def test_hidden_marriage_does_not_trigger_warning(self) -> None:
        self.marriage(access_level=AccessLevel.ADMIN_ONLY)
        self.assertEqual(self.post_marriage().status_code, 302)

    @staticmethod
    def input(code: str, **values) -> EventInput:
        return EventInput(event_type=EventType.objects.get(code=code), **values)

    def test_forged_people_are_rejected_without_leak(self) -> None:
        deleted = self.person("Smazaný", deleted_at=timezone.now())
        archived = self.person("Archivní", deleted_at=None)
        Person.objects.filter(pk=archived.pk).update(archived_at=timezone.now())
        for spouse in (self.hidden, deleted, archived, self.anna):
            with self.subTest(spouse=spouse.first_name):
                response = self.post_marriage(spouse=spouse)
                self.assertEqual(response.status_code, 200)
                self.assertNotContains(response, "Skrytec")
                with self.assertRaises(ValidationError) as caught:
                    create_person_marriage(
                        person=self.anna,
                        spouse=spouse,
                        data=self.input("marriage"),
                        actor=self.editor,
                    )
                self.assertEqual(
                    caught.exception.messages,
                    ["Vybranou osobu nelze pro tuto událost použít."],
                )
        response = self.client.post(
            self.url("marriage-create", self.anna),
            self.event_data(counterpart=999999),
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Event.objects.exists())
        self.assertNotContains(
            self.client.get(self.url("marriage-create", self.anna)), "Skrytec"
        )

    def test_failure_while_saving_leaves_no_event(self) -> None:
        with patch(
            "events.services.replace_event_participants",
            side_effect=RuntimeError,
        ), self.assertRaises(RuntimeError):
            self.post_marriage()
        self.assertFalse(Event.objects.exists())

    # --- rozvod ------------------------------------------------------------

    def test_divorce_needs_visible_active_marriage(self) -> None:
        self.marriage(archived_at=timezone.now())
        self.marriage(deleted_at=timezone.now())
        self.marriage(access_level=AccessLevel.ADMIN_ONLY)
        self.marriage(second=self.hidden)
        for response in (
            self.client.get(self.url("divorce-create", self.anna)),
            self.client.get(self.url("divorce-create", self.anna), **HX),
            self.post_divorce(),
        ):
            self.assertContains(response, "Nejdřív proto zapište sňatek")
            self.assertNotContains(response, 'name="counterpart"')
            self.assertNotContains(response, "Skrytec")
        with self.assertRaises(ValidationError):
            create_person_divorce(
                person=self.anna,
                spouse=self.jan,
                data=self.input("divorce"),
                actor=self.editor,
            )
        self.assertFalse(Event.objects.filter(event_type__code="divorce"))

    def test_divorce_offers_only_spouses_and_saves_both(self) -> None:
        self.marriage(year=1950)
        page = self.client.get(self.url("divorce-create", self.anna))
        self.assertContains(
            page, f'<option value="{self.jan.pk}" selected>', 
        )
        self.assertNotContains(page, ">Svědek Petr")
        self.assertEqual(self.post_divorce(spouse=self.petr).status_code, 200)
        self.assertEqual(self.post_divorce().status_code, 302)
        divorce = Event.objects.get(event_type__code="divorce")
        self.assertEqual(divorce.participants.count(), 2)
        self.assertIn("Rozvod · Jan Novák", self.card("events", self.anna))
        self.assertIn("Rozvod · Anna Nováková", self.card("events", self.jan))

    def test_divorced_couple_is_rejected_until_provable_remarriage(self) -> None:
        self.marriage(year=1950)
        self.divorce(year=1960)
        self.assertContains(self.post_divorce(), "už je rozvedená")
        self.marriage(year=1970, date_qualifier=DateQualifier.APPROXIMATE)
        self.assertContains(self.post_divorce(), "už je rozvedená")
        self.marriage(year=1970)
        self.assertEqual(self.post_divorce(start_year="").status_code, 302)

    def test_hidden_divorce_is_not_hinted(self) -> None:
        self.marriage(year=1950)
        self.divorce(year=1960, access_level=AccessLevel.ADMIN_ONLY)
        self.assertEqual(self.post_divorce().status_code, 302)

    # --- společná úprava a životní cyklus ------------------------------------

    def test_edit_from_either_card_changes_shared_event(self) -> None:
        event = self.marriage()
        EventParticipant.objects.filter(person=self.anna).update(note="n")
        page = self.client.get(self.url("marriage-edit", self.jan, event))
        self.assertContains(page, "Anna Nováková")
        self.assertContains(page, "nelze vyměnit")
        self.assertNotContains(page, 'name="counterpart"')
        response = self.client.post(
            self.url("marriage-edit", self.jan, event),
            self.event_data(
                date_precision=DatePrecision.YEAR,
                start_year=1951,
                counterpart=self.petr.pk,
            ),
        )
        self.assertEqual(response.status_code, 302)
        self.assertIn("1951", self.card("events", self.anna))
        self.assertEqual(
            set(event.participants.values_list("person_id", "note")),
            {(self.anna.pk, "n"), (self.jan.pk, "")},
        )

    def test_archive_restore_and_counts_apply_to_both(self) -> None:
        event = self.marriage()
        confirm = self.client.get(self.url("event-archive", self.anna, event))
        self.assertContains(confirm, "Událost je společná")
        self.assertContains(confirm, "Jan Novák")
        self.client.post(self.url("event-archive", self.anna, event))
        for person, other in ((self.anna, "Jan Novák"), (self.jan, "Anna Nováková")):
            card = self.card("events", person)
            self.assertNotIn("Sňatek ·", card)
            self.assertIn("Archiv (1)", card)
            self.assertIn(f"Sňatek · {other}", self.card("event-archive-list", person))
            summary = self.card("archive", person)
            self.assertIn("Archivované události (1)", summary)
            self.assertEqual(summary.count(f"Sňatek · {other}"), 1)
        self.assertEqual(
            get_visible_archived_life_events(actor=self.editor).count(), 1
        )
        self.assertContains(
            self.client.get(self.url("event-restore", self.jan, event)),
            "Událost je společná",
        )
        self.client.post(self.url("event-restore", self.jan, event))
        self.assertIn("Sňatek · Jan Novák", self.card("events", self.anna))

    def test_trash_restore_and_purge_apply_to_both(self) -> None:
        event = self.marriage()
        confirm = self.client.get(self.url("event-trash", self.jan, event))
        self.assertContains(confirm, "Událost je společná")
        self.client.post(self.url("event-trash", self.jan, event))
        for person in (self.anna, self.jan):
            self.assertNotIn("Sňatek ·", self.card("events", person))
        trash = self.client.get(reverse("trash:list")).content.decode()
        self.assertEqual(trash.count("<strong>Sňatek</strong>"), 1)
        self.assertIn("Anna Nováková", trash)
        self.assertIn("Jan Novák", trash)
        self.client.post(reverse("trash:restore", args=("udalost", event.pk)))
        for person in (self.anna, self.jan):
            self.assertIn("Sňatek ·", self.card("events", person))
        self.client.post(self.url("event-trash", self.anna, event))
        self.client.post(reverse("trash:purge", args=("udalost", event.pk)))
        self.assertFalse(Event.objects.exists())
        self.assertFalse(EventParticipant.objects.exists())

    def test_only_author_or_trash_admin_may_trash(self) -> None:
        event = self.marriage(created_by=self.user(None, "someone"))
        self.assertNotIn("Smazat", self.card("events", self.anna))
        url = self.url("event-trash", self.anna, event)
        self.assertEqual(self.client.post(url).status_code, 403)
        admin = self.client_for(self.user(None, "root", is_superuser=True))
        self.assertEqual(admin.post(url).status_code, 302)

    # --- popisky a neprozrazování --------------------------------------------

    def test_witness_card_detail_and_pdf_name_role_and_principals(self) -> None:
        event = self.event(
            "marriage",
            (self.anna, "spouse"),
            (self.jan, "spouse"),
            (self.petr, "witness"),
        )
        label = "Svědek · Sňatek: "
        card = self.card("events", self.petr)
        self.assertIn(label, card)
        self.assertIn("Anna Nováková", card)
        self.assertIn("Jan Novák", card)
        for action in ("upravit", "archivovat", "smazat"):
            self.assertNotIn(f"/{event.pk}/{action}/", card)
        for name in ("event-archive", "event-trash", "marriage-edit"):
            url = self.url(name, self.petr, event)
            self.assertEqual(self.client.get(url).status_code, 404)
            self.assertEqual(
                self.client.post(url, self.event_data()).status_code, 404
            )
        self.assertContains(
            self.client.get(self.url("event-detail", self.petr, event)), label
        )
        self.assertTrue(
            self.pdf(self.petr, self.editor).events[0].title.startswith(label)
        )
        self.assertEqual(
            self.pdf(self.anna, self.editor).events[0].title,
            "Sňatek · Jan Novák",
        )

    def test_hidden_spouse_is_omitted_without_trace(self) -> None:
        event = self.event(
            "marriage",
            (self.anna, "spouse"),
            (self.hidden, "spouse"),
            (self.petr, "witness"),
        )
        for client in (self.client, self.client_for()):
            for person in (self.anna, self.petr):
                for page in (
                    self.card("events", person, client),
                    client.get(
                        self.url("event-detail", person, event)
                    ).content.decode(),
                ):
                    self.assertNotIn("Skrytec", page)
                    self.assertNotIn("Tajný", page)
                    self.assertNotIn("Sňatek ·", page)
        self.assertIn("Svědek · Sňatek: Anna Nováková", self.card("events", self.petr))
        for actor in (self.editor, AnonymousUser()):
            self.assertEqual(self.pdf(self.anna, actor).events[0].title, "Sňatek")
        url = self.url("event-archive", self.anna, event)
        self.assertEqual(self.client.post(url).status_code, 404)

    def test_side_role_with_hidden_principals_has_no_names(self) -> None:
        self.event("marriage", (self.hidden, "spouse"), (self.petr, "witness"))
        self.assertIn("Svědek · Sňatek</a>", self.card("events", self.petr))

    # --- oprávnění a jednotné 404 --------------------------------------------

    def test_roles_direct_get_and_post(self) -> None:
        event = self.marriage()
        inactive = self.user("Editor", "gone")
        inactive_client = self.client_for(inactive)
        inactive.is_active = False
        inactive.save()
        denied = (
            self.client_for(),
            self.client_for(self.user("Čtenář", "reader")),
            inactive_client,
        )
        for client in denied:
            self.assertIn("Sňatek · Jan Novák", self.card("events", self.anna, client))
            self.assertNotIn("Přidat sňatek", self.card("events", self.anna, client))
            for url in (
                self.url("marriage-create", self.anna),
                self.url("divorce-create", self.anna),
                self.url("marriage-edit", self.anna, event),
                self.url("event-archive", self.anna, event),
                self.url("event-trash", self.anna, event),
            ):
                self.assertEqual(client.get(url).status_code, 403)
                self.assertEqual(client.post(url).status_code, 403)
        for actor in (AnonymousUser(), inactive):
            with self.assertRaises(PermissionDenied):
                create_person_divorce(
                    person=self.anna,
                    spouse=self.jan,
                    data=self.input("divorce"),
                    actor=actor,
                )
        self.assertEqual(Event.objects.count(), 1)
        self.assertIn("Přidat sňatek", self.card("events", self.anna))
        manager = self.user("Správce", "manager")
        expected = 200 if manager.has_perm("events.add_event") else 403
        self.assertEqual(
            self.client_for(manager)
            .get(self.url("marriage-create", self.anna))
            .status_code,
            expected,
        )

    def test_unavailable_events_share_the_same_404(self) -> None:
        events = [
            self.marriage(access_level=AccessLevel.ADMIN_ONLY),
            self.marriage(deleted_at=timezone.now()),
            self.marriage(self.jan, self.petr),
        ]
        pages = {
            self.stable(self.client.get(self.url("marriage-edit", self.anna, pk)))
            for pk in [*events, 999999]
        }
        self.assertEqual(len(pages), 1)
        for pk in [*events, 999999]:
            self.assertEqual(
                self.client.post(
                    self.url("marriage-edit", self.anna, pk), self.event_data()
                ).status_code,
                404,
            )
        divorce = self.divorce()
        self.assertEqual(
            self.client.get(
                self.url("marriage-edit", self.anna, divorce)
            ).status_code,
            404,
        )
        for name in ("marriage-create", "divorce-create"):
            self.assertEqual(
                self.client.get(self.url(name, self.hidden)).status_code, 404
            )

    def test_card_query_count_is_constant(self) -> None:
        def count() -> int:
            with CaptureQueriesContext(connection) as queries:
                self.card("events", self.anna)
            return len(queries)

        self.marriage()
        self.card("events", self.anna)
        before = count()
        for index in range(4):
            self.marriage(second=self.person(f"Další{index}"))
        self.assertEqual(count(), before)
