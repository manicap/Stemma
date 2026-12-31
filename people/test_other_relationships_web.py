"""Jiná událost, sourozenci, rodinné přátelství a jiná vazba."""

from django.contrib.auth.models import AnonymousUser
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone

from common.choices import (
    AccessLevel,
    DatePrecision,
    DateQualifier,
    VerificationStatus,
)
from events.models import Event

from .family_test_base import HX, FamilyTestCase
from .models import Relationship
from .use_cases import (
    PERSON_SIBLING_TYPE_CODES,
    RelationshipDetailsInput,
    create_person_relationship,
    update_person_relationship,
)

FIELDS = (
    "counterpart",
    "date_precision",
    "date_qualifier",
    "start_year",
    "start_month",
    "start_day",
    "end_year",
    "end_month",
    "end_day",
    "original_date_text",
    "date_note",
    "note",
    "access_level",
    "verification_status",
)
KINDS = (
    ("sibling", "sibling"),
    ("friend", "family_friend"),
    ("other", "other"),
)


class OtherRelationshipsWebTests(FamilyTestCase):
    @staticmethod
    def data(**overrides):
        return {
            "date_precision": DatePrecision.UNKNOWN,
            "date_qualifier": DateQualifier.NONE,
            "original_date_text": "",
            "date_note": "",
            "note": "Kolega z dílny",
            "access_level": AccessLevel.PUBLIC,
            "verification_status": VerificationStatus.UNCONFIRMED,
        } | overrides

    def create(self, kind, counterpart=None, client=None, **data):
        return (client or self.client).post(
            self.url(f"relationship-create-{kind}", self.anna),
            self.data(counterpart=(counterpart or self.jan).pk, **data),
        )

    def use_case(self, kind, **values):
        return create_person_relationship(
            **{
                "person": self.anna,
                "kind": kind,
                "counterpart": self.jan,
                "data": RelationshipDetailsInput(note="x"),
                "actor": self.editor,
            }
            | values
        )

    def share_parent(self, **values) -> None:
        for child in (self.anna, self.jan):
            self.relationship(
                "biological_parent", self.petr, child, **values
            )

    def test_forms_render_every_field(self) -> None:
        for kind, code in KINDS:
            url = self.url(f"relationship-create-{kind}", self.anna)
            self.assert_fields(url, *FIELDS)
            link = self.relationship(code, self.anna, self.jan, note="n")
            self.assert_fields(
                self.url("relationship-edit", self.anna, link), "note"
            )
        self.assert_fields(
            self.url("relationship-create-sibling", self.anna),
            "relationship_type_code",
        )
        self.assert_fields(
            self.url("other-create", self.anna), "title", "end_year"
        )

    def test_create_every_kind_and_show_on_both_cards(self) -> None:
        for kind, code in KINDS:
            with self.subTest(kind=kind):
                self.assertRedirects(
                    self.create(kind), self.url("relationships", self.anna)
                )
                link = Relationship.objects.get(relationship_type__code=code)
                self.assertEqual(link.created_by, self.editor)
                self.assertEqual(
                    {link.person_a_id, link.person_b_id},
                    {self.anna.pk, self.jan.pk},
                )
        card = self.card("relationships", self.anna)
        for label in ("bratr", "rodinný přítel", "související osoba"):
            self.assertIn(f"<small>{label}</small>", card)
        self.assertIn("sestra", self.card("relationships", self.jan))

    def test_only_other_note_is_shown_and_required(self) -> None:
        self.create("friend", note="Důvěrná poznámka")
        self.assertNotIn(
            "Důvěrná poznámka", self.card("relationships", self.anna)
        )
        for note in ("", "   "):
            self.assertEqual(self.create("other", note=note).status_code, 200)
            with self.assertRaises(ValidationError):
                self.use_case("other", data=RelationshipDetailsInput(note=note))
        self.create("other")
        for person in (self.anna, self.jan):
            self.assertIn("Kolega z dílny", self.card("relationships", person))
        self.assertIn(
            "související osoba: Kolega z dílny",
            self.pdf(self.anna, self.editor).relationships[0].lines,
        )
        link = Relationship.objects.get(relationship_type__code="other")
        response = self.client.post(
            self.url("relationship-edit", self.anna, link), self.data(note=" ")
        )
        self.assertEqual(response.status_code, 200)
        link.refresh_from_db()
        self.assertEqual(link.note, "Kolega z dílny")

    def test_every_sibling_type_and_forged_type(self) -> None:
        for code in PERSON_SIBLING_TYPE_CODES:
            self.assertEqual(
                self.create("sibling", relationship_type_code=code).status_code,
                302,
            )
        for code in ("spouse", "godparent", "biological_parent", "partner"):
            self.assertEqual(
                self.create("sibling", relationship_type_code=code).status_code,
                200,
            )
            with self.assertRaises(ValidationError):
                self.use_case("sibling", relationship_type_code=code)
        self.assertEqual(Relationship.objects.count(), 4)
        for kind in ("spouse", "godparent"):
            with self.assertRaises(ValidationError):
                self.use_case(kind)

    def test_period_is_supported_and_displayed(self) -> None:
        self.create(
            "sibling",
            relationship_type_code="step_sibling",
            date_precision=DatePrecision.RANGE,
            start_year=1950,
            end_year=1960,
        )
        self.assertIn("1950–1960", self.card("relationships", self.anna))

    def test_biological_sibling_is_rejected_when_derived(self) -> None:
        self.share_parent()
        response = self.create("sibling")
        self.assertContains(response, "už vyplývá ze společného")
        self.assertFalse(
            Relationship.objects.filter(relationship_type__code="sibling")
        )
        self.assertEqual(
            self.create(
                "sibling", relationship_type_code="social_sibling"
            ).status_code,
            302,
        )
        link = Relationship.objects.get(
            relationship_type__code="social_sibling"
        )
        self.assertContains(
            self.client.post(
                self.url("relationship-edit", self.anna, link),
                self.data(relationship_type_code="sibling"),
            ),
            "už vyplývá ze společného",
        )

    def test_hidden_common_parent_is_not_hinted(self) -> None:
        for child in (self.anna, self.jan):
            self.relationship("biological_parent", self.hidden, child)
        self.share_parent(access_level=AccessLevel.ADMIN_ONLY)
        self.assertEqual(self.create("sibling").status_code, 302)

    def test_stored_sibling_stays_editable_after_parents_are_known(
        self,
    ) -> None:
        self.create("sibling")
        self.share_parent()
        link = Relationship.objects.get(relationship_type__code="sibling")
        self.assertEqual(
            self.client.post(
                self.url("relationship-edit", self.anna, link),
                self.data(note="nová", relationship_type_code="sibling"),
            ).status_code,
            302,
        )

    def test_type_changes_only_among_sibling_types(self) -> None:
        self.create("sibling")
        link = Relationship.objects.get()
        url = self.url("relationship-edit", self.jan, link)
        self.client.post(
            url, self.data(relationship_type_code="adoptive_sibling")
        )
        link.refresh_from_db()
        self.assertEqual(link.relationship_type.code, "adoptive_sibling")
        for code in ("biological_parent", "partner", "other"):
            self.assertEqual(
                self.client.post(
                    url, self.data(relationship_type_code=code)
                ).status_code,
                200,
            )
            with self.assertRaises(ValidationError):
                update_person_relationship(
                    person=self.anna,
                    relationship=link,
                    relationship_type_code=code,
                    data=RelationshipDetailsInput(note="x"),
                    actor=self.editor,
                )

    def test_duplicate_is_rejected(self) -> None:
        self.create("friend")
        self.assertContains(self.create("friend"), "již existuje")

    def test_archive_restore_trash_and_purge(self) -> None:
        titles = {
            "sibling": "Biologické sourozenectví",
            "family_friend": "Rodinné přátelství",
            "other": "Jiná vazba: Kolega z dílny",
        }
        for kind, code in KINDS:
            with self.subTest(kind=kind):
                self.create(kind)
                link = Relationship.objects.get(relationship_type__code=code)
                self.client.post(
                    self.url("relationship-archive", self.anna, link)
                )
                for person in (self.anna, self.jan):
                    self.assertIn(
                        self.url("relationship-restore", person, link),
                        self.card("relationship-archive-list", person),
                    )
                self.client.post(
                    self.url("relationship-restore", self.jan, link)
                )
                link.refresh_from_db()
                self.assertIsNone(link.archived_at)
                self.client.post(self.url("relationship-trash", self.jan, link))
                trash = self.client.get(reverse("trash:list"))
                self.assertContains(trash, f"<strong>{titles[code]}</strong>")
                self.assertNotContains(trash, "a dítě")
                self.client.post(
                    reverse("trash:restore", args=("vazba", link.pk))
                )
                link.refresh_from_db()
                self.assertIsNone(link.deleted_at)
                self.client.post(self.url("relationship-trash", self.anna, link))
                self.client.post(reverse("trash:purge", args=("vazba", link.pk)))
                self.assertFalse(Relationship.objects.filter(pk=link.pk))

    def test_forged_and_hidden_people_are_rejected(self) -> None:
        for kind, _code in KINDS:
            for person in (self.hidden, self.anna):
                response = self.create(kind, person)
                self.assertEqual(response.status_code, 200)
                self.assertNotContains(response, "Skrytec")
                with self.assertRaises(ValidationError):
                    self.use_case(kind, counterpart=person)
        self.relationship("other", self.anna, self.hidden, note="Tajná vazba")
        for client in (self.client, self.client_for()):
            card = self.card("relationships", self.anna, client)
            self.assertNotIn("Tajná vazba", card)
            self.assertNotIn("Skrytec", card)
        self.assertEqual(self.pdf(self.anna, self.editor).relationships, ())

    def test_unavailable_links_share_404(self) -> None:
        links = [
            self.relationship("other", self.jan, self.petr, note="n"),
            self.relationship(
                "sibling",
                self.anna,
                self.jan,
                access_level=AccessLevel.ADMIN_ONLY,
            ),
            self.relationship(
                "family_friend", self.anna, self.jan, deleted_at=timezone.now()
            ),
            self.relationship("spouse", self.anna, self.jan),
            self.relationship("godparent", self.anna, self.jan),
            999999,
        ]
        pages = set()
        for link in links:
            url = self.url("relationship-edit", self.anna, link)
            pages.add(self.stable(self.client.get(url)))
            self.assertEqual(
                self.client.post(url, self.data()).status_code, 404
            )
        self.assertEqual(len(pages), 1)

    def test_roles_direct_get_and_post(self) -> None:
        inactive = self.user("Editor", "gone")
        inactive_client = self.client_for(inactive)
        inactive.is_active = False
        inactive.save()
        for client in (
            self.client_for(),
            self.client_for(self.user("Čtenář", "reader")),
            inactive_client,
        ):
            self.assertNotIn(
                "Přidat sourozence", self.card("relationships", self.anna, client)
            )
            for kind, _code in KINDS:
                url = self.url(f"relationship-create-{kind}", self.anna)
                self.assertEqual(client.get(url).status_code, 403)
                self.assertEqual(
                    self.create(kind, client=client).status_code, 403
                )
            url = self.url("other-create", self.anna)
            self.assertEqual(client.get(url).status_code, 403)
            self.assertEqual(client.post(url).status_code, 403)
        for actor in (AnonymousUser(), inactive):
            with self.assertRaises(PermissionDenied):
                self.use_case("friend", actor=actor)
        self.assertFalse(Relationship.objects.exists())
        manager = self.user("Správce", "manager")
        self.assertEqual(
            self.create("friend", client=self.client_for(manager)).status_code,
            302 if manager.has_perm("people.add_relationship") else 403,
        )

    def test_card_queries_do_not_grow(self) -> None:
        def count() -> int:
            with CaptureQueriesContext(connection) as queries:
                self.card("relationships", self.anna)
            return len(queries)

        self.create("other")
        count()
        before = count()
        for index in range(4):
            person = self.person(f"Další{index}")
            self.relationship("other", self.anna, person, note="n")
            self.relationship("family_friend", self.anna, person)
        self.assertEqual(count(), before)

    # --- jiná událost ----------------------------------------------------------

    def test_other_event_needs_title_supports_range_and_repeats(self) -> None:
        url = self.url("other-create", self.anna)
        self.assertEqual(
            self.client.post(url, self.event_data()).status_code, 200
        )
        self.assertFalse(Event.objects.exists())
        values = self.event_data(
            title="Cesta",
            date_precision=DatePrecision.RANGE,
            start_year=1950,
            end_year=1951,
        )
        response = self.client.post(url, values, follow=True)
        self.assertContains(response, "Událost byla uložena.")
        self.assertContains(self.client.post(url, values, **HX), "1950–1951")
        self.assertEqual(Event.objects.count(), 2)
        event = Event.objects.first()
        self.assertEqual(event.participants.get().role.code, "subject")
        self.client.post(self.url("event-archive", self.anna, event))
        self.assertIn("Cesta", self.card("event-archive-list", self.anna))
        self.client.post(self.url("event-trash", self.anna, event))
        self.assertContains(
            self.client.get(reverse("trash:list")), "Jiná událost: Cesta"
        )

    def test_relocation_is_displayed_but_not_offered(self) -> None:
        event = self.event("relocation", (self.anna, "subject"))
        card = self.card("events", self.anna)
        self.assertIn("Stěhování", card)
        self.assertNotIn("Přidat stěhování", card)
        self.assertNotIn(f"/udalosti/{event.pk}/upravit/", card)
