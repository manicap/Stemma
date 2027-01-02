"""Boční panel: přidání, úpravy a potvrzení nad kartou osoby."""

import re

from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.test import TestCase
from django.urls import reverse

from common.choices import AccessLevel, DatePrecision
from events.models import Event, EventParticipant, EventType, ParticipantRole
from health.models import HealthRecord, HealthRecordType
from materials.models import AttachmentCategory, AttachmentRole
from places.models import (
    GraveSite,
    GraveSiteType,
    PersonGraveSite,
    PersonGraveSiteRole,
    Residence,
    ResidenceType,
)

from .models import (
    NameType,
    Person,
    PersonName,
    Relationship,
    RelationshipType,
)

HTMX = {"HX-Request": "true", "HX-Target": "person-detail"}


class PersonPanelTests(TestCase):
    @classmethod
    def setUpTestData(cls) -> None:
        user_model = get_user_model()
        cls.manager = user_model.objects.create_user("manager")
        cls.manager.groups.add(Group.objects.get(name="Správce"))
        # Zápis zdraví žádná skupina automaticky nemá.
        cls.manager.user_permissions.add(
            *Permission.objects.filter(
                codename__in=("add_healthrecord", "change_healthrecord")
            )
        )
        cls.reader = user_model.objects.create_user("reader")
        cls.reader.groups.add(Group.objects.get(name="Čtenář"))
        cls.anna = Person.objects.create(first_name="Anna", last_name="Nováková")
        cls.jan = Person.objects.create(first_name="Jan", last_name="Novák")
        cls.hidden = Person.objects.create(
            first_name="Skrytá", access_level=AccessLevel.ADMIN_ONLY
        )
        cls.birth = Event.objects.create(
            event_type=EventType.objects.get(code="birth"),
            start_year=1900,
            date_precision=DatePrecision.YEAR,
            created_by=cls.manager,
        )
        cls.participant = EventParticipant.objects.create(
            event=cls.birth,
            person=cls.anna,
            role=ParticipantRole.objects.get(
                code="born_person"
            ),
        )
        cls.relationship = Relationship.objects.create(
            relationship_type=RelationshipType.objects.get(code="partner"),
            person_a=cls.anna,
            person_b=cls.jan,
            created_by=cls.manager,
        )
        cls.residence = Residence.objects.create(
            person=cls.anna,
            residence_type=ResidenceType.objects.first(),
            address_text="Dlouhá 1",
            created_by=cls.manager,
        )
        cls.grave = GraveSite.objects.create(
            grave_site_type=GraveSiteType.objects.first(),
            cemetery_name="Lesní hřbitov",
        )
        cls.grave_link = PersonGraveSite.objects.create(
            person=cls.anna,
            grave_site=cls.grave,
            role=PersonGraveSiteRole.objects.first(),
            created_by=cls.manager,
        )
        cls.name = PersonName.objects.create(
            person=cls.anna,
            name_type=NameType.objects.get(code="birth_name"),
            value="Malá",
        )
        AttachmentCategory.objects.create(name="Dokument", code="document")
        AttachmentRole.objects.create(name="Příloha", code="attachment")
        cls.health = HealthRecord.objects.create(
            person=cls.anna,
            record_type=HealthRecordType.objects.create(
                name="Úraz", code="injury"
            ),
            title="Zlomenina",
            access_level=AccessLevel.RESTRICTED,
            created_by=cls.manager,
        )

    def setUp(self) -> None:
        self.client.force_login(self.manager)

    def url(self, name: str, *ids: int, person=None) -> str:
        return reverse(
            f"people:{name}", args=((person or self.anna).pk, *ids)
        )

    def panel_urls(self) -> tuple[str, ...]:
        """Každý formulář a potvrzení, které karta osoby nabízí."""

        record = self.residence.pk
        return (
            reverse("people:create"),
            self.url("edit"),
            self.url("add"),
            *(
                self.url(f"relationship-create-{kind}")
                for kind in (
                    "parent",
                    "child",
                    "partner",
                    "guardian",
                    "sibling",
                    "friend",
                    "other",
                )
            ),
            self.url("relationship-edit", self.relationship.pk),
            self.url("relationship-archive", self.relationship.pk),
            self.url("relationship-trash", self.relationship.pk),
            self.url("death-create"),
            self.url("marriage-create"),
            self.url("divorce-create"),
            self.url("birth-edit", self.birth.pk),
            self.url("event-archive", self.birth.pk),
            self.url("event-trash", self.birth.pk),
            self.url("residence-create"),
            self.url("residence-edit", record),
            self.url("residence-archive", record),
            self.url("residence-trash", record),
            self.url("grave-link-create"),
            self.url("grave-link-picker"),
            self.url("grave-link-attach", self.grave.pk),
            self.url("grave-link-edit", self.grave_link.pk),
            self.url("grave-link-archive", self.grave_link.pk),
            self.url("name-create"),
            self.url("name-edit", self.name.pk),
            self.url("name-archive", self.name.pk),
            self.url("health-record-create"),
            self.url("health-record-edit", self.health.pk),
            self.url("health-record-archive", self.health.pk),
            self.url("material-attachment-create"),
        )

    def assert_fields_rendered(self, response, url: str) -> None:
        """Každé pole formuláře je vykreslené, až na čekající potvrzení."""

        html = response.content.decode()
        # Jediná šablona vrací Context, více šablon jejich seznam.
        contexts = (
            response.context
            if isinstance(response.context, list)
            else [response.context]
        )
        found = [
            value
            for context in contexts
            for value in context.flatten().values()
            if isinstance(value, forms.BaseForm)
        ]
        for form in {id(form): form for form in found}.values():
            hidden = getattr(form, "hidden_field_names", ())
            for field in form:
                with self.subTest(url=url, field=field.name):
                    self.assertEqual(
                        f'name="{field.html_name}"' in html,
                        field.name not in hidden,
                    )

    def test_every_form_opens_in_panel_over_htmx(self) -> None:
        for url in self.panel_urls():
            with self.subTest(url=url):
                response = self.client.get(url, headers=HTMX)
                html = response.content.decode()
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response["HX-Retarget"], "#person-panel")
                self.assertEqual(response["HX-Reswap"], "innerHTML")
                self.assertNotIn("<html", html)
                self.assertEqual(html.count('role="dialog"'), 1)
                label = re.search(r'role="dialog" aria-labelledby="([^"]+)"', html)
                self.assertIn(f'id="{label[1]}"', html)
                self.assertIn("data-panel-close", html)
                self.assertNotIn('class="person-card"', html)
            self.assert_fields_rendered(response, url)

    def test_direct_address_shows_card_with_open_panel(self) -> None:
        for url in self.panel_urls():
            with self.subTest(url=url):
                response = self.client.get(url)
                card, panel = response.content.decode().split(
                    'id="person-panel"'
                )
                self.assertIn('aria-live="polite" inert>', card)
                self.assertEqual(panel.count('role="dialog"'), 1)
                if url != reverse("people:create"):
                    self.assertIn('class="person-card"', card)
                    self.assertIn("Anna Nováková", card)
            self.assert_fields_rendered(response, url)

    def test_card_itself_has_no_panel_and_is_not_inert(self) -> None:
        response = self.client.get(self.url("detail"))
        self.assertNotContains(response, "side-panel")
        self.assertNotContains(response, "inert>")
        response = self.client.get(self.url("detail"), headers=HTMX)
        self.assertNotIn("HX-Retarget", response)

    def test_rare_fields_are_folded_and_error_unfolds_them(self) -> None:
        url = self.url("residence-create")
        page = self.client.get(url, headers=HTMX).content.decode()
        folded = page.split('<details class="form-more">')[1]
        for name in ("note", "access_level", "verification_status"):
            self.assertIn(f'name="{name}"', folded)
        response = self.client.post(
            url, {"access_level": "neexistuje"}, headers=HTMX
        )
        self.assertContains(response, '<details class="form-more" open>')

    def test_required_note_of_other_relationship_is_never_folded(self) -> None:
        page = self.client.get(
            self.url("relationship-create-other"), headers=HTMX
        ).content.decode()
        self.assertIn('name="note"', page.split("<details")[0])

    def test_invalid_form_keeps_panel_with_values(self) -> None:
        url = self.url("residence-create")
        data = {"address_text": "Nová 7", "access_level": "public"}
        response = self.client.post(url, data, headers=HTMX)
        self.assertEqual(response["HX-Retarget"], "#person-panel")
        self.assertContains(response, 'value="Nová 7"')
        self.assertContains(response, "data-form-error-summary")
        self.assertContains(response, 'data-dirty="true"')
        page = self.client.post(url, data)
        self.assertContains(page, 'value="Nová 7"')
        self.assertContains(page, 'class="person-card"')

    def test_saved_form_returns_card_and_list(self) -> None:
        response = self.client.post(
            self.url("residence-create"),
            {
                "residence_type": ResidenceType.objects.first().pk,
                "address_text": "Nová 7",
                "access_level": "public",
                "verification_status": "unconfirmed",
            },
            headers=HTMX,
        )
        self.assertNotIn("HX-Retarget", response)
        self.assertContains(response, 'class="person-card"')
        self.assertContains(response, 'id="person-browser-results"')
        self.assertContains(response, "Nová 7")
        self.assertNotContains(response, "side-panel")

    def test_grave_search_keeps_its_own_target(self) -> None:
        response = self.client.get(
            self.url("grave-link-picker") + "?hledat=les",
            headers=HTMX | {"HX-Target": "grave-results"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("HX-Retarget", response)

    def test_add_offers_only_possible_and_permitted_actions(self) -> None:
        page = self.client.get(self.url("add"), headers=HTMX)
        for name in (
            "death-create",
            "family-child",
            "relationship-create-partner",
            "residence-create",
            "grave-link-picker",
            "name-create",
            "material-attachment-create",
            "health-record-create",
        ):
            self.assertContains(page, f'href="{self.url(name)}"')
        # Narození už je zapsané.
        self.assertNotContains(page, self.url("birth-create"))

        self.client.force_login(self.reader)
        for _ in range(2):
            page = self.client.get(self.url("add"), headers=HTMX)
            self.assertContains(page, "teď nemůžete nic přidat")
            self.assertNotContains(page, "panel-choices")
            self.assertNotContains(
                self.client.get(self.url("detail")), self.url("add")
            )
            self.client.logout()

    def test_archived_person_offers_nothing_to_add(self) -> None:
        Person.objects.filter(pk=self.anna.pk).update(
            archived_at=self.anna.created_at
        )
        response = self.client.get(self.url("add"), headers=HTMX)
        if response.status_code == 200:
            self.assertNotContains(response, "panel-choices")
        else:
            self.assertEqual(response.status_code, 404)

    def test_hidden_and_missing_person_look_the_same(self) -> None:
        self.client.force_login(self.reader)
        for headers in ({}, HTMX):
            hidden = self.client.get(
                self.url("add", person=self.hidden), headers=headers
            )
            missing = self.client.get(
                reverse("people:add", args=(999999,)), headers=headers
            )
            self.assertEqual(hidden.status_code, 404)
            self.assertEqual(missing.status_code, 404)
            self.assertNotContains(hidden, "Skrytá", status_code=404)
