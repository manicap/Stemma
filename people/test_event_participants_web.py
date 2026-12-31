"""Správa účastníků události a kmotrovství odvozené ze křtu."""

from unittest.mock import patch

from django.contrib.auth.models import AnonymousUser
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from common.choices import AccessLevel, Gender
from events.life_events import LIFE_EVENT_KINDS, principal_role_code
from events.models import EventParticipant, ParticipantRole
from events.participant_use_cases import (
    add_event_participant,
    get_offered_participant_roles,
    remove_event_participant,
    update_event_participant,
)

from .family_test_base import HX, FamilyTestCase
from .models import Person
from .selectors import get_visible_relationship_overview


def role(code: str) -> ParticipantRole:
    return ParticipantRole.objects.get(code=code)


class EventParticipantsWebTests(FamilyTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.wedding = self.marriage()

    def add_url(self, person=None, event=None) -> str:
        return self.url(
            "event-participant-add", person or self.anna, event or self.wedding
        )

    def action_url(self, action, participant, person=None, event=None) -> str:
        return self.url(
            f"event-participant-{action}",
            person or self.anna,
            event or self.wedding,
            participant,
        )

    def add(self, person=None, code="witness", note="", client=None, **headers):
        return (client or self.client).post(
            self.add_url(),
            {
                "counterpart": (person or self.petr).pk,
                "role": role(code).pk,
                "note": note,
            },
            **headers,
        )

    def witness(self, person=None, code="witness", note="") -> EventParticipant:
        return EventParticipant.objects.create(
            event=self.wedding,
            person=person or self.petr,
            role=role(code),
            note=note,
        )

    def rows(self) -> set:
        return set(
            self.wedding.participants.values_list(
                "person_id", "role__code", "note"
            )
        )

    SPOUSES = property(
        lambda self: {
            (self.anna.pk, "spouse", ""),
            (self.jan.pk, "spouse", ""),
        }
    )

    # --- formuláře a zápis -------------------------------------------------

    def test_forms_render_every_field(self) -> None:
        witness = self.witness()
        self.assert_fields(self.add_url(), "counterpart", "role", "note")
        self.assert_fields(self.action_url("edit", witness), "role", "note")
        self.assertNotContains(
            self.client.get(self.action_url("edit", witness)),
            'name="counterpart"',
        )
        for headers in ({}, HX):
            self.assertContains(
                self.client.get(self.action_url("remove", witness), **headers),
                "Petr",
            )

    def test_add_edit_remove_and_keep_the_others(self) -> None:
        self.assertRedirects(
            self.add(note=" Bratr ženicha "),
            self.url("event-detail", self.anna, self.wedding),
        )
        witness = (self.petr.pk, "witness", "Bratr ženicha")
        self.assertEqual(self.rows(), self.SPOUSES | {witness})
        self.assertIn("Svědek · Sňatek: ", self.card("events", self.petr))
        for person in (self.anna, self.jan):
            self.assertContains(
                self.client.get(self.url("event-detail", person, self.wedding)),
                "Svědek Petr",
            )
        other = self.witness(self.person("Eva"), note="druhá")
        current = self.wedding.participants.get(person=self.petr)
        response = self.client.post(
            self.action_url("edit", current, person=self.jan),
            {"role": role("participant").pk, "note": "nová"},
            **HX,
        )
        self.assertContains(response, "Účastník byl upraven.")
        self.assertEqual(
            response.headers["HX-Push-Url"],
            self.url("event-detail", self.jan, self.wedding),
        )
        current = self.wedding.participants.get(person=self.petr)
        self.assertEqual((current.role.code, current.note), ("participant", "nová"))
        response = self.client.post(self.action_url("remove", current), **HX)
        self.assertContains(response, "Účastník byl odebrán.")
        self.assertEqual(
            self.rows(), self.SPOUSES | {(other.person_id, "witness", "druhá")}
        )

    def test_note_is_visible_only_in_the_form(self) -> None:
        witness = self.witness(note="Tajná poznámka")
        detail = self.url("event-detail", self.anna, self.wedding)
        self.assertNotContains(self.client.get(detail), "Tajná poznámka")
        self.assertContains(
            self.client.get(self.action_url("edit", witness)), "Tajná poznámka"
        )

    def test_event_edit_keeps_participants_and_notes(self) -> None:
        self.witness(note="poznámka")
        before = self.rows()
        self.client.post(
            self.url("marriage-edit", self.anna, self.wedding),
            self.event_data(title="Svatba"),
        )
        self.assertEqual(self.rows(), before)

    def test_same_person_in_same_role_is_rejected_in_czech(self) -> None:
        self.add()
        self.assertContains(self.add(), "Tato osoba už u události v této roli je.")
        self.assertEqual(self.add(code="participant").status_code, 302)
        participant = self.wedding.participants.get(role__code="participant")
        response = self.client.post(
            self.action_url("edit", participant),
            {"role": role("witness").pk, "note": ""},
        )
        self.assertContains(response, "Tato osoba už u události v této roli je.")
        self.assertEqual(self.wedding.participants.count(), 4)

    def test_failure_while_saving_keeps_all_participants(self) -> None:
        self.witness(note="n")
        before = self.rows()
        with patch.object(
            EventParticipant.objects, "create", side_effect=RuntimeError
        ), self.assertRaises(RuntimeError):
            update_event_participant(
                person=self.anna,
                event=self.wedding,
                participant_id=self.wedding.participants.get(
                    person=self.petr
                ).pk,
                role=role("participant"),
                actor=self.editor,
            )
        self.assertEqual(self.rows(), before)

    # --- nabídka rolí ------------------------------------------------------

    def test_offered_roles_per_type(self) -> None:
        for kind in LIFE_EVENT_KINDS:
            event = self.event(kind.code, title="X")
            codes = set(
                get_offered_participant_roles(event).values_list(
                    "code", flat=True
                )
            )
            self.assertNotIn(principal_role_code(kind.code), codes)
            self.assertNotIn("parent", codes)
            self.assertEqual("godparent" in codes, kind.code == "baptism")
        other = self.event("other", title="X")
        self.assertEqual(
            list(
                get_offered_participant_roles(other).values_list(
                    "code", flat=True
                )
            ),
            ["witness", "participant", "other"],
        )

    def test_forged_roles_are_rejected(self) -> None:
        for code in ("spouse", "parent", "godparent", "born_person"):
            with self.subTest(code=code):
                self.assertEqual(self.add(code=code).status_code, 200)
                with self.assertRaises(ValidationError):
                    add_event_participant(
                        person=self.anna,
                        event=self.wedding,
                        participant=self.petr,
                        role=role(code),
                        actor=self.editor,
                    )
        self.assertEqual(self.rows(), self.SPOUSES)

    def test_stored_role_not_offered_can_only_be_removed(self) -> None:
        parent = self.witness(code="parent")
        detail = self.client.get(
            self.url("event-detail", self.anna, self.wedding)
        )
        self.assertNotContains(detail, self.action_url("edit", parent))
        self.assertContains(detail, self.action_url("remove", parent))
        self.assertEqual(
            self.client.get(self.action_url("edit", parent)).status_code, 404
        )
        self.add(self.person("Eva"))
        self.assertIn((self.petr.pk, "parent", ""), self.rows())
        self.assertEqual(
            self.client.post(self.action_url("remove", parent)).status_code, 302
        )
        self.assertNotIn((self.petr.pk, "parent", ""), self.rows())

    # --- osoby ---------------------------------------------------------------

    def test_forged_people_are_rejected_without_leak(self) -> None:
        archived = self.person("Archivní")
        Person.objects.filter(pk=archived.pk).update(archived_at=timezone.now())
        deleted = self.person("Smazaný", deleted_at=timezone.now())
        page = self.client.get(self.add_url())
        for name in ("Skrytec", "Archivní", "Smazaný", ">Novák Jan"):
            self.assertNotContains(page, name)
        for person in (self.hidden, archived, deleted, self.jan):
            with self.subTest(person=person.first_name):
                response = self.add(person)
                self.assertEqual(response.status_code, 200)
                self.assertNotContains(response, "Skrytec")
                with self.assertRaises(ValidationError) as caught:
                    add_event_participant(
                        person=self.anna,
                        event=self.wedding,
                        participant=person,
                        role=role("witness"),
                        actor=self.editor,
                    )
                self.assertNotIn("Skrytec", str(caught.exception))
        self.assertEqual(self.rows(), self.SPOUSES)

    def test_hidden_participant_blocks_management_like_event_edit(self) -> None:
        self.witness(self.hidden)
        self.assertEqual(self.client.get(self.add_url()).status_code, 404)
        self.assertEqual(self.add().status_code, 404)
        self.assertNotContains(
            self.client.get(self.url("event-detail", self.anna, self.wedding)),
            "Skrytec",
        )

    # --- oprávnění -----------------------------------------------------------

    def test_principal_foreign_and_missing_participants_are_404(self) -> None:
        spouse = self.wedding.participants.get(person=self.jan)
        foreign = self.event(
            "baptism", (self.anna, "baptized_person"), (self.petr, "godparent")
        ).participants.get(person=self.petr)
        pages = set()
        for participant in (spouse, foreign, 999999):
            for action in ("edit", "remove"):
                url = self.action_url(action, participant)
                response = self.client.get(url)
                self.assertEqual(response.status_code, 404)
                pages.add(self.stable(response))
                self.assertEqual(
                    self.client.post(url, {"role": 1}).status_code, 404
                )
        self.assertEqual(len(pages), 1)
        self.assertEqual(self.wedding.participants.count(), 2)

    def test_management_only_from_principal_card_and_active_event(self) -> None:
        witness = self.witness()
        detail = self.client.get(
            self.url("event-detail", self.petr, self.wedding)
        )
        self.assertNotContains(detail, "/ucastnici/")
        self.assertEqual(
            self.client.get(self.add_url(person=self.petr)).status_code, 404
        )
        self.assertEqual(
            self.client.post(
                self.action_url("remove", witness, person=self.petr)
            ).status_code,
            404,
        )
        for values in (
            {"archived_at": timezone.now()},
            {"deleted_at": timezone.now()},
            {"access_level": AccessLevel.ADMIN_ONLY},
        ):
            event = self.marriage(**values)
            self.assertEqual(
                self.client.get(self.add_url(event=event)).status_code, 404
            )
        relocation = self.event("relocation", (self.anna, "subject"))
        self.assertEqual(
            self.client.get(self.add_url(event=relocation)).status_code, 404
        )

    def test_roles_direct_get_and_post(self) -> None:
        witness = self.witness()
        inactive = self.user("Editor", "gone")
        inactive_client = self.client_for(inactive)
        inactive.is_active = False
        inactive.save()
        for client in (
            self.client_for(),
            self.client_for(self.user("Čtenář", "reader")),
            inactive_client,
        ):
            detail = client.get(
                self.url("event-detail", self.anna, self.wedding)
            )
            self.assertContains(detail, "Svědek Petr")
            self.assertNotContains(detail, "/ucastnici/")
            for url in (
                self.add_url(),
                self.action_url("edit", witness),
                self.action_url("remove", witness),
            ):
                self.assertEqual(client.get(url).status_code, 403)
                self.assertEqual(client.post(url).status_code, 403)
        for actor in (AnonymousUser(), inactive):
            with self.assertRaises(PermissionDenied):
                remove_event_participant(
                    person=self.anna,
                    event=self.wedding,
                    participant_id=witness.pk,
                    actor=actor,
                )
        self.assertEqual(self.wedding.participants.count(), 3)
        manager = self.user("Správce", "manager")
        self.assertEqual(
            self.client_for(manager).get(self.add_url()).status_code,
            200 if manager.has_perm("events.change_event") else 403,
        )

    def test_detail_query_count_is_constant(self) -> None:
        url = self.url("event-detail", self.anna, self.wedding)

        def count() -> int:
            with CaptureQueriesContext(connection) as queries:
                self.client.get(url)
            return len(queries)

        self.witness()
        self.client.get(url)
        before = count()
        for index in range(4):
            self.witness(self.person(f"Další{index}"))
        self.assertEqual(count(), before)


class DerivedGodparentWebTests(FamilyTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.child = self.person("Ema", "Malá", gender=Gender.FEMALE)

    def baptism(self, *godparents, child=None, **values):
        return self.event(
            "baptism",
            (child or self.child, "baptized_person"),
            *((person, "godparent") for person in godparents),
            **values,
        )

    def labels(self, person, actor=None) -> dict[int, list[str]]:
        return {
            item.person.pk: [reason.label for reason in item.reasons]
            for item in get_visible_relationship_overview(
                person=person, actor=actor or self.editor
            )
        }

    def test_both_cards_and_pdf_show_godparenthood(self) -> None:
        event = self.baptism(self.petr, self.anna, year=1980)
        self.assertEqual(
            self.labels(self.child),
            {self.petr.pk: ["kmotr"], self.anna.pk: ["kmotra"]},
        )
        # Kmotři mezi sebou vztah nemají.
        self.assertEqual(self.labels(self.petr), {self.child.pk: ["kmotřenka"]})
        for person in (self.child, self.petr):
            card = self.card("relationships", person)
            self.assertIn("Křest 1980", card)
            self.assertIn(self.url("event-detail", person, event), card)
            self.assertNotIn("Upravit vztah", card)
        self.assertEqual(
            self.pdf(self.petr, self.editor).relationships[0].lines,
            ("kmotřenka (křest 1980)",),
        )

    def test_adding_godparent_in_detail_creates_the_relationship(self) -> None:
        event = self.baptism()
        self.client.post(
            self.url("event-participant-add", self.child, event),
            {
                "counterpart": self.petr.pk,
                "role": role("godparent").pk,
                "note": "",
            },
        )
        self.assertEqual(self.labels(self.petr), {self.child.pk: ["kmotřenka"]})

    def test_hidden_inputs_leave_no_trace(self) -> None:
        self.baptism(self.hidden)
        self.baptism(self.petr, access_level=AccessLevel.ADMIN_ONLY)
        self.baptism(self.petr, archived_at=timezone.now())
        self.baptism(self.petr, deleted_at=timezone.now())
        self.baptism(self.petr, child=self.hidden)
        for actor, client in (
            (self.editor, self.client),
            (AnonymousUser(), self.client_for()),
        ):
            for person in (self.child, self.petr):
                self.assertEqual(self.labels(person, actor), {})
                self.assertEqual(self.pdf(person, actor).relationships, ())
                card = self.card("relationships", person, client)
                self.assertNotIn("Skrytec", card)
                self.assertNotIn("kmotř", card)

    def test_stored_link_merges_with_baptism(self) -> None:
        link = self.relationship("godparent", self.petr, self.child)
        self.assertEqual(self.labels(self.child), {self.petr.pk: ["kmotr"]})
        self.baptism(self.petr)
        for person, other in ((self.child, self.petr), (self.petr, self.child)):
            items = get_visible_relationship_overview(
                person=person, actor=self.editor
            )
            self.assertEqual([item.person.pk for item in items], [other.pk])
            (reason,) = items[0].reasons
            self.assertEqual(reason.relationship_ids, (link.pk,))
            self.assertEqual(len(reason.events), 1)

    def test_godparent_type_is_not_offered_and_queries_are_constant(
        self,
    ) -> None:
        self.assertNotIn("Přidat kmotr", self.card("relationships", self.child))
        event = self.baptism(self.petr)

        def count() -> int:
            with CaptureQueriesContext(connection) as queries:
                self.labels(self.child)
            return len(queries)

        before = count()
        for index in range(4):
            EventParticipant.objects.create(
                event=event,
                person=self.person(f"Kmotr{index}"),
                role=role("godparent"),
            )
        self.assertEqual(count(), before)
        self.assertEqual(len(self.labels(self.child)), 5)
